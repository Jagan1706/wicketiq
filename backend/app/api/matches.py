"""Match, ball feed, intelligence, ML prediction, and admin simulator endpoints."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import require_admin
from app.database.session import get_db
from app.ml.predictor import ml_engine
from app.models.entities import (
    Ball,
    Highlight,
    Innings,
    Match,
    MatchEvent,
    Notification,
    PlayerStat,
    User,
)
from app.schemas.contracts import (
    BallOut,
    BallsResponse,
    InningsOut,
    MatchSummaryOut,
    SimulateRequest,
)
from app.services.score_engine import calc_run_rate, format_overs
from app.simulator.engine import simulate_next_ball

router = APIRouter(prefix="/api/matches", tags=["matches"])


async def _build_match_summary(db: AsyncSession, match: Match) -> MatchSummaryOut:
    innings_rows = (
        await db.execute(
            select(Innings)
            .where(Innings.match_id == match.id)
            .order_by(Innings.innings_number.asc())
        )
    ).scalars().all()
    latest_seq = (
        await db.execute(
            select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match.id)
        )
    ).scalar_one()

    innings_out = [
        InningsOut(
            innings_number=inn.innings_number,
            batting_team=inn.batting_team,
            bowling_team=inn.bowling_team,
            runs=inn.runs,
            wickets=inn.wickets,
            legal_balls=inn.legal_balls,
            overs=format_overs(inn.legal_balls),
            run_rate=calc_run_rate(inn.runs, inn.legal_balls),
            extras=inn.extras,
            is_completed=inn.is_completed,
        )
        for inn in innings_rows
    ]

    return MatchSummaryOut(
        id=match.id,
        title=match.title,
        team_a=match.team_a,
        team_b=match.team_b,
        team_a_short=match.team_a_short,
        team_b_short=match.team_b_short,
        venue=match.venue,
        overs_limit=match.overs_limit,
        status=match.status,
        current_innings=match.current_innings,
        batting_team=match.batting_team,
        bowling_team=match.bowling_team,
        target_runs=match.target_runs,
        latest_seq=int(latest_seq),
        innings=innings_out,
    )


@router.get("", response_model=list[MatchSummaryOut])
async def list_matches(db: Annotated[AsyncSession, Depends(get_db)]) -> list[MatchSummaryOut]:
    """List all matches with live scoreboard summaries."""
    matches = (await db.execute(select(Match).order_by(Match.id.asc()))).scalars().all()
    return [await _build_match_summary(db, m) for m in matches]


@router.get("/{match_id}", response_model=MatchSummaryOut)
async def get_match(
    match_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MatchSummaryOut:
    """Get a single match and its scoreboard summary."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")
    return await _build_match_summary(db, match)


@router.get("/{match_id}/balls", response_model=BallsResponse)
async def get_balls_since(
    match_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    since: int = Query(default=0, ge=0),
) -> BallsResponse:
    """Return every ball for a match with seq > since in ascending order."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    balls = (
        await db.execute(
            select(Ball)
            .where(Ball.match_id == match_id, Ball.seq > since)
            .order_by(Ball.seq.asc())
        )
    ).scalars().all()
    return BallsResponse(balls=[BallOut.model_validate(b) for b in balls])


@router.post("/{match_id}/simulate")
async def simulate_match_balls(
    match_id: str,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: SimulateRequest | None = None,
) -> dict[str, Any]:
    """Admin-only endpoint to manually simulate one or more deliveries."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    count = payload.count if payload else 1
    events = []
    for _ in range(count):
        ev = await simulate_next_ball(db, match_id)
        events.append(ev)
    return {"simulated": len(events), "events": events}


@router.get("/{match_id}/intelligence")
async def get_match_intelligence(
    match_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return player batting/bowling analytics, wagon wheel, pitch map, and run-rate trend."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    players = (
        await db.execute(select(PlayerStat).where(PlayerStat.match_id == match_id))
    ).scalars().all()
    balls = (
        await db.execute(
            select(Ball).where(Ball.match_id == match_id).order_by(Ball.seq.asc())
        )
    ).scalars().all()

    batting = [
        {
            "name": p.player_name,
            "team": p.team,
            "runs": p.runs_scored,
            "balls": p.balls_faced,
            "fours": p.fours,
            "sixes": p.sixes,
            "is_out": p.is_out,
            "strike_rate": round((p.runs_scored * 100) / p.balls_faced, 1)
            if p.balls_faced > 0
            else 0.0,
        }
        for p in players
        if p.balls_faced > 0 or p.runs_scored > 0
    ]
    batting.sort(key=lambda x: (-x["runs"], x["balls"]))

    bowling = [
        {
            "name": p.player_name,
            "team": p.team,
            "overs": format_overs(p.overs_bowled_balls),
            "runs": p.runs_conceded,
            "wickets": p.wickets_taken,
            "economy": calc_run_rate(p.runs_conceded, p.overs_bowled_balls),
        }
        for p in players
        if p.overs_bowled_balls > 0
    ]
    bowling.sort(key=lambda x: (-x["wickets"], x["runs"]))

    wagon_wheel = [
        {
            "seq": b.seq,
            "batter": b.batter,
            "runs": b.batter_runs,
            "angle": b.shot_angle,
            "distance": b.shot_distance,
        }
        for b in balls
        if b.batter_runs > 0
    ][-40:]

    pitch_map = [
        {
            "seq": b.seq,
            "bowler": b.bowler,
            "x": b.pitch_x,
            "y": b.pitch_y,
            "runs": b.total_runs,
            "is_wicket": b.is_wicket,
        }
        for b in balls[-40:]
    ]

    # Over-by-over run progression
    over_totals: dict[str, int] = {}
    for b in balls:
        key = f"I{b.innings_number}-Ov{b.over_number}"
        over_totals[key] = over_totals.get(key, 0) + b.total_runs
    over_progression = [{"over": k, "runs": v} for k, v in list(over_totals.items())[-20:]]

    return {
        "batting": batting,
        "bowling": bowling,
        "wagon_wheel": wagon_wheel,
        "pitch_map": pitch_map,
        "over_progression": over_progression,
    }


@router.get("/{match_id}/ml-predictions")
async def get_ml_predictions(
    match_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return Scikit-learn ML predictions (win probability, next-over runs, total, momentum)."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    innings = (
        await db.execute(
            select(Innings).where(
                Innings.match_id == match_id,
                Innings.innings_number == match.current_innings,
            )
        )
    ).scalar_one_or_none()

    recent_balls = (
        await db.execute(
            select(Ball)
            .where(Ball.match_id == match_id, Ball.innings_number == match.current_innings)
            .order_by(Ball.seq.desc())
            .limit(12)
        )
    ).scalars().all()

    recent_12_runs = sum(b.total_runs for b in recent_balls)
    recent_12_wickets = sum(1 for b in recent_balls if b.is_wicket)

    return ml_engine.predict(
        batting_team=match.batting_team,
        bowling_team=match.bowling_team,
        runs=innings.runs if innings else 0,
        wickets=innings.wickets if innings else 0,
        legal_balls=innings.legal_balls if innings else 0,
        overs_limit=match.overs_limit,
        target_runs=match.target_runs,
        recent_12_runs=recent_12_runs,
        recent_12_wickets=recent_12_wickets,
    )


@router.get("/{match_id}/moments")
async def get_match_moments(
    match_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    event_type: str | None = Query(default=None),
) -> dict[str, Any]:
    """Return Moment Finder timeline, AI innings highlights, and wicket notifications."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    events_q = select(MatchEvent).where(MatchEvent.match_id == match_id)
    if event_type:
        events_q = events_q.where(MatchEvent.event_type == event_type)
    events = (
        await db.execute(events_q.order_by(MatchEvent.seq.desc()).limit(30))
    ).scalars().all()

    highlights = (
        await db.execute(
            select(Highlight)
            .where(Highlight.match_id == match_id)
            .order_by(Highlight.id.desc())
            .limit(12)
        )
    ).scalars().all()

    notifications = (
        await db.execute(
            select(Notification)
            .where(Notification.match_id == match_id)
            .order_by(Notification.id.desc())
            .limit(15)
        )
    ).scalars().all()

    return {
        "events": [
            {
                "id": e.id,
                "seq": e.seq,
                "event_type": e.event_type,
                "title": e.title,
                "description": e.description,
                "created_at": e.created_at,
            }
            for e in events
        ],
        "highlights": [
            {
                "id": h.id,
                "innings_number": h.innings_number,
                "seq": h.seq,
                "category": h.category,
                "headline": h.headline,
                "summary": h.summary,
            }
            for h in highlights
        ],
        "notifications": [
            {
                "id": n.id,
                "type": n.notif_type,
                "title": n.title,
                "body": n.body,
                "created_at": n.created_at,
            }
            for n in notifications
        ],
    }
