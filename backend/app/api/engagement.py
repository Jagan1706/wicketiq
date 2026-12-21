"""Predictions, leaderboard, FanVerse chat, and CricketGPT Ask endpoints."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.entities import ChatMessage, Match, Prediction, User
from app.schemas.contracts import (
    AskRequest,
    AskResponse,
    ChatMessageOut,
    ChatReactionRequest,
    ChatRequest,
    LeaderboardEntry,
    PredictionOut,
    PredictionRequest,
)
from app.services.ai_service import answer_match_question, moderate_chat_message
from app.services.prediction_service import get_leaderboard, submit_prediction
from app.services.realtime_bus import realtime_bus
from app.websocket.hub import match_channel

router = APIRouter(prefix="/api/matches/{match_id}", tags=["engagement"])


@router.post("/predictions", response_model=PredictionOut, status_code=status.HTTP_201_CREATED)
async def create_prediction(
    match_id: str,
    payload: PredictionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PredictionOut:
    """Submit a next-over runs bucket prediction (0-5, 6-10, 11+)."""
    pred = await submit_prediction(
        db=db,
        match_id=match_id,
        user=current_user,
        innings_number=payload.innings,
        over_number=payload.over,
        bucket=payload.bucket,
    )
    return PredictionOut.model_validate(pred)


@router.get("/predictions/me", response_model=list[PredictionOut])
async def get_my_predictions(
    match_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[PredictionOut]:
    """Return current user's prediction history for a match."""
    rows = (
        await db.execute(
            select(Prediction)
            .where(Prediction.match_id == match_id, Prediction.user_id == current_user.id)
            .order_by(Prediction.innings_number.desc(), Prediction.over_number.desc())
        )
    ).scalars().all()
    return [PredictionOut.model_validate(r) for r in rows]


@router.get("/leaderboard", response_model=list[LeaderboardEntry])
async def match_leaderboard(
    match_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[LeaderboardEntry]:
    """Return live prediction leaderboard for a match."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    rows = await get_leaderboard(db, match_id)
    return [LeaderboardEntry(**r) for r in rows]


@router.get("/chat", response_model=list[ChatMessageOut])
async def get_chat_messages(
    match_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ChatMessageOut]:
    """Fetch recent FanVerse chat messages for a match."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    msgs = (
        await db.execute(
            select(ChatMessage)
            .where(ChatMessage.match_id == match_id, ChatMessage.is_flagged.is_(False))
            .order_by(ChatMessage.id.desc())
            .limit(50)
        )
    ).scalars().all()

    return [
        ChatMessageOut(
            id=m.id,
            match_id=m.match_id,
            user_id=m.user_id,
            user_name=m.user_name,
            team_flair=m.team_flair,
            text=m.text,
            reactions=json.loads(m.reactions_json or "{}"),
            created_at=m.created_at,
        )
        for m in reversed(msgs)
    ]


@router.post("/chat", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
async def post_chat_message(
    match_id: str,
    payload: ChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChatMessageOut:
    """Post a FanVerse chat message with 5 msg/10s rate limit and AI moderation (HTTP 422 on abuse)."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    # 1. Rate limit: 5 messages per 10 seconds per user
    allowed = await realtime_bus.check_rate_limit(
        key=f"chat_rl:{match_id}:{current_user.id}",
        limit=5,
        window_seconds=10,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded: max 5 messages per 10 seconds",
        )

    # 2. AI Moderation: abusive messages must return HTTP 422
    text_clean = payload.text.strip()
    is_abusive, reason = await moderate_chat_message(text_clean)
    if is_abusive:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Message rejected by moderation: {reason}",
        )

    msg = ChatMessage(
        match_id=match_id,
        user_id=current_user.id,
        user_name=current_user.name,
        team_flair=payload.team_flair or current_user.favorite_team,
        text=text_clean,
        reactions_json="{}",
        is_flagged=False,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    out = ChatMessageOut(
        id=msg.id,
        match_id=msg.match_id,
        user_id=msg.user_id,
        user_name=msg.user_name,
        team_flair=msg.team_flair,
        text=msg.text,
        reactions={},
        created_at=msg.created_at,
    )

    await realtime_bus.publish(
        match_channel(match_id),
        {"type": "chat", "message": out.model_dump(mode="json")},
    )
    return out


@router.post("/chat/{message_id}/react", response_model=ChatMessageOut)
async def react_to_chat_message(
    match_id: str,
    message_id: int,
    payload: ChatReactionRequest,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChatMessageOut:
    """Add an emoji reaction to a chat message."""
    msg = await db.get(ChatMessage, message_id)
    if msg is None or msg.match_id != match_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Chat message not found")

    reactions = json.loads(msg.reactions_json or "{}")
    reactions[payload.emoji] = int(reactions.get(payload.emoji, 0)) + 1
    msg.reactions_json = json.dumps(reactions)
    await db.commit()
    await db.refresh(msg)

    return ChatMessageOut(
        id=msg.id,
        match_id=msg.match_id,
        user_id=msg.user_id,
        user_name=msg.user_name,
        team_flair=msg.team_flair,
        text=msg.text,
        reactions=reactions,
        created_at=msg.created_at,
    )


@router.post("/ask", response_model=AskResponse)
async def ask_cricket_gpt(
    match_id: str,
    payload: AskRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AskResponse:
    """CricketGPT: answer questions grounded strictly in verified match statistics."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    res = await answer_match_question(db, match_id, payload.question)
    return AskResponse(**res)
