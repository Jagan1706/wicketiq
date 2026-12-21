"""Prediction submission, over-locking, scoring, and leaderboard service."""

from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from fastapi import HTTPException, status

from app.models.entities import (
    Achievement,
    Ball,
    Match,
    Notification,
    Prediction,
    PredictionScore,
    User,
)
from app.services.score_engine import bucket_for_runs, score_prediction


async def submit_prediction(
    db: AsyncSession,
    match_id: str,
    user: User,
    innings_number: int,
    over_number: int,
    bucket: str,
) -> Prediction:
    """Validate over lock, enforce 1 prediction per fan per over, and persist."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found")

    if match.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Match is already completed; predictions are closed",
        )

    if over_number > match.overs_limit:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Over {over_number} exceeds match limit of {match.overs_limit}",
        )

    if innings_number < match.current_innings:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Innings already completed; predictions are locked",
        )

    # Lock prediction if any ball has already been bowled in this over
    ball_count_q = select(func.count(Ball.id)).where(
        Ball.match_id == match_id,
        Ball.innings_number == innings_number,
        Ball.over_number == over_number,
    )
    balls_in_over = (await db.execute(ball_count_q)).scalar_one()
    if balls_in_over > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Predictions for innings {innings_number} over {over_number} are locked",
        )

    prediction = Prediction(
        match_id=match_id,
        user_id=user.id,
        innings_number=innings_number,
        over_number=over_number,
        bucket=bucket,
    )
    db.add(prediction)
    try:
        await db.commit()
        await db.refresh(prediction)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a prediction for this over",
        ) from exc

    return prediction


async def score_completed_over(
    db: AsyncSession,
    match_id: str,
    innings_number: int,
    over_number: int,
) -> int:
    """Score all unscored predictions for a completed over. Returns count scored."""
    preds_q = select(Prediction).where(
        Prediction.match_id == match_id,
        Prediction.innings_number == innings_number,
        Prediction.over_number == over_number,
        Prediction.is_scored.is_(False),
    )
    predictions = (await db.execute(preds_q)).scalars().all()
    if not predictions:
        return 0

    runs_q = select(func.coalesce(func.sum(Ball.total_runs), 0)).where(
        Ball.match_id == match_id,
        Ball.innings_number == innings_number,
        Ball.over_number == over_number,
    )
    over_runs = int((await db.execute(runs_q)).scalar_one())
    actual_bucket = bucket_for_runs(over_runs)

    for pred in predictions:
        pts = score_prediction(pred.bucket, actual_bucket)
        pred.points_awarded = pts
        pred.is_scored = True

        score_q = select(PredictionScore).where(
            PredictionScore.match_id == match_id,
            PredictionScore.user_id == pred.user_id,
        )
        board = (await db.execute(score_q)).scalar_one_or_none()
        if board is None:
            board = PredictionScore(
                match_id=match_id,
                user_id=pred.user_id,
                total_points=0,
                exact_hits=0,
                adjacent_hits=0,
                total_predictions=0,
            )
            db.add(board)
            await db.flush()

        board.total_points += pts
        board.total_predictions += 1
        if pts == 10:
            board.exact_hits += 1
            await _maybe_award_achievement(
                db,
                pred.user_id,
                "SHARPSHOOTER",
                "Sharpshooter",
                "Nailed an exact over-runs bucket (+10 pts)",
            )
            if board.exact_hits >= 3:
                await _maybe_award_achievement(
                    db,
                    pred.user_id,
                    "ORACLE_HAT_TRICK",
                    "Cricket Oracle",
                    "Hit 3 exact over predictions in a match",
                )
        elif pts == 3:
            board.adjacent_hits += 1
        board.updated_at = datetime.now(timezone.utc)

        if pts > 0:
            db.add(
                Notification(
                    match_id=match_id,
                    user_id=pred.user_id,
                    notif_type="prediction_scored",
                    title=f"+{pts} pts! Over {over_number} scored {over_runs} runs",
                    body=f"Your prediction ({pred.bucket}) vs actual ({actual_bucket}).",
                )
            )

    await db.commit()
    return len(predictions)


async def _maybe_award_achievement(
    db: AsyncSession,
    user_id: str,
    code: str,
    name: str,
    description: str,
) -> None:
    existing = (
        await db.execute(
            select(Achievement).where(
                Achievement.user_id == user_id,
                Achievement.code == code,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            Achievement(
                user_id=user_id,
                code=code,
                name=name,
                description=description,
            )
        )


async def get_leaderboard(db: AsyncSession, match_id: str, limit: int = 25) -> list[dict]:
    """Return ranked prediction leaderboard for a match."""
    q = (
        select(PredictionScore, User.name)
        .join(User, User.id == PredictionScore.user_id)
        .where(PredictionScore.match_id == match_id)
        .order_by(
            PredictionScore.total_points.desc(),
            PredictionScore.exact_hits.desc(),
            PredictionScore.updated_at.asc(),
        )
        .limit(limit)
    )
    rows = (await db.execute(q)).all()
    return [
        {
            "rank": idx + 1,
            "user_id": score.user_id,
            "name": name,
            "total_points": score.total_points,
            "exact_hits": score.exact_hits,
            "adjacent_hits": score.adjacent_hits,
            "total_predictions": score.total_predictions,
        }
        for idx, (score, name) in enumerate(rows)
    ]
