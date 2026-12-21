"""Always-live cricket ball simulator, match seeder, and event broadcaster."""

import asyncio
import random
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.core.security import hash_password
from app.database.session import AsyncSessionLocal
from app.models.entities import (
    AICommentary,
    Ball,
    Highlight,
    Innings,
    Match,
    MatchEvent,
    Notification,
    PlayerStat,
    User,
)
from app.services.ai_service import (
    build_grounded_ball_commentary,
    build_innings_highlights,
    gather_verified_match_facts,
)
from app.services.prediction_service import get_leaderboard, score_completed_over
from app.ml.predictor import ml_engine
from app.services.realtime_bus import realtime_bus
from app.services.score_engine import calc_run_rate, format_overs
from app.websocket.hub import match_channel

_match_locks: dict[str, asyncio.Lock] = {}

TEAM_ROSTERS = {
    "India": [
        ("R. Sharma", "batter"),
        ("Y. Jaiswal", "batter"),
        ("V. Kohli", "batter"),
        ("S. Yadav", "batter"),
        ("H. Pandya", "all-rounder"),
        ("R. Pant", "wicketkeeper"),
        ("R. Jadeja", "all-rounder"),
        ("A. Patel", "all-rounder"),
        ("J. Bumrah", "bowler"),
        ("A. Singh", "bowler"),
        ("K. Yadav", "bowler"),
    ],
    "Australia": [
        ("T. Head", "batter"),
        ("M. Marsh", "all-rounder"),
        ("S. Smith", "batter"),
        ("G. Maxwell", "all-rounder"),
        ("M. Stoinis", "all-rounder"),
        ("T. David", "batter"),
        ("J. Inglis", "wicketkeeper"),
        ("P. Cummins", "bowler"),
        ("M. Starc", "bowler"),
        ("A. Zampa", "bowler"),
        ("J. Hazlewood", "bowler"),
    ],
    "England": [
        ("P. Salt", "batter"),
        ("J. Buttler", "wicketkeeper"),
        ("W. Jacks", "all-rounder"),
        ("H. Brook", "batter"),
        ("L. Livingstone", "all-rounder"),
        ("M. Ali", "all-rounder"),
        ("S. Curran", "all-rounder"),
        ("J. Archer", "bowler"),
        ("A. Rashid", "bowler"),
        ("M. Wood", "bowler"),
        ("R. Topley", "bowler"),
    ],
}

WICKET_TYPES = ["caught", "bowled", "lbw", "caught behind", "run out"]


def _get_lock(match_id: str) -> asyncio.Lock:
    if match_id not in _match_locks:
        _match_locks[match_id] = asyncio.Lock()
    return _match_locks[match_id]


async def seed_initial_data(db: AsyncSession) -> None:
    """Seed admin user, always-live 'demo' match, and secondary match if missing."""
    admin = (
        await db.execute(select(User).where(User.email == "admin@wicketiq.ai"))
    ).scalar_one_or_none()
    if admin is None:
        db.add(
            User(
                email="admin@wicketiq.ai",
                name="WicketIQ Admin",
                hashed_password=hash_password("admin123"),
                role="admin",
                favorite_team="IND",
            )
        )

    matches_to_seed = [
        {
            "id": "demo",
            "title": "India vs Australia — Champions T20 Live",
            "team_a": "India",
            "team_b": "Australia",
            "team_a_short": "IND",
            "team_b_short": "AUS",
            "venue": "Wankhede Stadium, Mumbai",
            "overs_limit": 20,
            "batting_team": "India",
            "bowling_team": "Australia",
        },
        {
            "id": "ind-eng-2026",
            "title": "India vs England — Super 8 Clash",
            "team_a": "India",
            "team_b": "England",
            "team_a_short": "IND",
            "team_b_short": "ENG",
            "venue": "Narendra Modi Stadium, Ahmedabad",
            "overs_limit": 20,
            "batting_team": "England",
            "bowling_team": "India",
        },
    ]

    for m_cfg in matches_to_seed:
        existing = await db.get(Match, m_cfg["id"])
        if existing is None:
            match = Match(
                id=m_cfg["id"],
                title=m_cfg["title"],
                team_a=m_cfg["team_a"],
                team_b=m_cfg["team_b"],
                team_a_short=m_cfg["team_a_short"],
                team_b_short=m_cfg["team_b_short"],
                venue=m_cfg["venue"],
                overs_limit=m_cfg["overs_limit"],
                status="live",
                current_innings=1,
                batting_team=m_cfg["batting_team"],
                bowling_team=m_cfg["bowling_team"],
            )
            db.add(match)
            await db.flush()

            db.add(
                Innings(
                    match_id=match.id,
                    innings_number=1,
                    batting_team=m_cfg["batting_team"],
                    bowling_team=m_cfg["bowling_team"],
                )
            )
            for team_name in (m_cfg["team_a"], m_cfg["team_b"]):
                for pname, prole in TEAM_ROSTERS.get(team_name, []):
                    db.add(
                        PlayerStat(
                            match_id=match.id,
                            player_name=pname,
                            team=team_name,
                            role=prole,
                        )
                    )

    await db.commit()


async def _reset_demo_match(db: AsyncSession, match: Match) -> None:
    """Reset the always-live demo match cleanly when both innings finish so it loops forever."""
    for model in (Ball, Innings, PlayerStat, MatchEvent, Highlight, AICommentary):
        rows = (await db.execute(select(model).where(model.match_id == match.id))).scalars().all()
        for r in rows:
            await db.delete(r)
    await db.flush()

    match.status = "live"
    match.current_innings = 1
    match.batting_team = match.team_a
    match.bowling_team = match.team_b
    match.target_runs = None

    db.add(
        Innings(
            match_id=match.id,
            innings_number=1,
            batting_team=match.team_a,
            bowling_team=match.team_b,
        )
    )
    for team_name in (match.team_a, match.team_b):
        for pname, prole in TEAM_ROSTERS.get(team_name, []):
            db.add(
                PlayerStat(
                    match_id=match.id,
                    player_name=pname,
                    team=team_name,
                    role=prole,
                )
            )
    await db.commit()


async def simulate_next_ball(db: AsyncSession, match_id: str) -> dict[str, Any]:
    """Generate, persist, and broadcast the next realistic delivery for a match."""
    async with _get_lock(match_id):
        match = await db.get(Match, match_id)
        if match is None:
            raise ValueError(f"Match {match_id} not found")

        if match.status == "completed":
            if match_id == "demo":
                await _reset_demo_match(db, match)
            else:
                raise ValueError(f"Match {match_id} is already completed")

        innings = (
            await db.execute(
                select(Innings).where(
                    Innings.match_id == match_id,
                    Innings.innings_number == match.current_innings,
                )
            )
        ).scalar_one()

        # Check if innings should transition before bowling next ball
        target_chased = (
            match.current_innings == 2
            and match.target_runs is not None
            and innings.runs >= match.target_runs
        )
        innings_over = (
            innings.wickets >= 10
            or innings.legal_balls >= match.overs_limit * 6
            or target_chased
        )
        if innings_over:
            innings.is_completed = True
            facts = await gather_verified_match_facts(db, match_id)
            hi_list = build_innings_highlights(
                innings.innings_number,
                innings.batting_team,
                innings.runs,
                innings.wickets,
                innings.legal_balls,
                facts.get("top_scorers", []),
                facts.get("top_bowlers", []),
            )
            max_seq_val = (
                await db.execute(
                    select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match_id)
                )
            ).scalar_one()
            for hi in hi_list:
                db.add(
                    Highlight(
                        match_id=match_id,
                        innings_number=innings.innings_number,
                        seq=int(max_seq_val),
                        category=hi["category"],
                        headline=hi["headline"],
                        summary=hi["summary"],
                    )
                )

            if match.current_innings == 1:
                match.target_runs = innings.runs + 1
                match.current_innings = 2
                match.batting_team, match.bowling_team = match.bowling_team, match.batting_team
                innings = Innings(
                    match_id=match_id,
                    innings_number=2,
                    batting_team=match.batting_team,
                    bowling_team=match.bowling_team,
                )
                db.add(innings)
                await db.commit()
            else:
                if match_id == "demo":
                    await _reset_demo_match(db, match)
                    innings = (
                        await db.execute(
                            select(Innings).where(
                                Innings.match_id == match_id,
                                Innings.innings_number == 1,
                            )
                        )
                    ).scalar_one()
                else:
                    match.status = "completed"
                    await db.commit()
                    return {"status": "completed", "match_id": match_id}

        # Determine next monotonic sequence number
        last_seq = (
            await db.execute(
                select(func.coalesce(func.max(Ball.seq), 0)).where(Ball.match_id == match_id)
            )
        ).scalar_one()
        next_seq = int(last_seq) + 1

        # Select active batters & bowler
        batters = (
            await db.execute(
                select(PlayerStat)
                .where(
                    PlayerStat.match_id == match_id,
                    PlayerStat.team == innings.batting_team,
                    PlayerStat.is_out.is_(False),
                )
                .order_by(PlayerStat.id.asc())
            )
        ).scalars().all()
        bowlers = (
            await db.execute(
                select(PlayerStat)
                .where(
                    PlayerStat.match_id == match_id,
                    PlayerStat.team == innings.bowling_team,
                    PlayerStat.role.in_(["bowler", "all-rounder"]),
                )
                .order_by(PlayerStat.id.asc())
            )
        ).scalars().all()

        striker = batters[0] if batters else None
        non_striker = batters[1] if len(batters) > 1 else striker
        over_number = (innings.legal_balls // 6) + 1
        bowler = bowlers[(over_number - 1) % len(bowlers)] if bowlers else None

        striker_name = striker.player_name if striker else "Batter 1"
        non_striker_name = non_striker.player_name if non_striker else "Batter 2"
        bowler_name = bowler.player_name if bowler else "Bowler 1"

        # Realistic T20 delivery outcome distribution
        outcome = random.choices(
            ["dot", "1", "2", "3", "4", "6", "wide", "noball", "wicket"],
            weights=[26, 30, 10, 2, 14, 7, 4, 2, 5],
            k=1,
        )[0]

        batter_runs = 0
        extras = 0
        extra_type = None
        is_wicket = False
        wicket_type = None
        dismissed_player = None
        is_legal = True

        if outcome in ("1", "2", "3", "4", "6"):
            batter_runs = int(outcome)
        elif outcome == "wide":
            extras = 1
            extra_type = "wide"
            is_legal = False
        elif outcome == "noball":
            extras = 1
            batter_runs = random.choice([0, 1, 4])
            extra_type = "noball"
            is_legal = False
        elif outcome == "wicket":
            is_wicket = True
            wicket_type = random.choice(WICKET_TYPES)
            dismissed_player = striker_name

        total_runs = batter_runs + extras
        ball_in_over = (innings.legal_balls % 6) + 1

        ball_dict = {
            "match_id": match_id,
            "innings_number": innings.innings_number,
            "seq": next_seq,
            "over_number": over_number,
            "ball_number": ball_in_over,
            "batter": striker_name,
            "non_striker": non_striker_name,
            "bowler": bowler_name,
            "batter_runs": batter_runs,
            "extras": extras,
            "extra_type": extra_type,
            "total_runs": total_runs,
            "is_wicket": is_wicket,
            "wicket_type": wicket_type,
            "dismissed_player": dismissed_player,
            "is_legal": is_legal,
        }

        # Immediate deterministic commentary so ball feed is never blank or delayed
        instant_commentary, _ = build_grounded_ball_commentary(ball_dict)

        ball = Ball(
            **ball_dict,
            shot_angle=round(random.uniform(0, 360), 1),
            shot_distance=round(
                random.uniform(0.75, 1.0) if batter_runs >= 4 else random.uniform(0.1, 0.7), 2
            ),
            pitch_x=round(random.uniform(-1.0, 1.0), 2),
            pitch_y=round(random.uniform(0.0, 1.0), 2),
            commentary=instant_commentary,
        )
        db.add(ball)

        # Update Innings totals
        innings.runs += total_runs
        innings.extras += extras
        if is_wicket:
            innings.wickets += 1
        if is_legal:
            innings.legal_balls += 1

        # Update PlayerStats
        if striker is not None:
            if extra_type != "wide":
                striker.balls_faced += 1
            striker.runs_scored += batter_runs
            if batter_runs == 4:
                striker.fours += 1
            elif batter_runs == 6:
                striker.sixes += 1
            if is_wicket:
                striker.is_out = True

        if bowler is not None:
            if is_legal:
                bowler.overs_bowled_balls += 1
            bowler.runs_conceded += total_runs
            if is_wicket and wicket_type != "run out":
                bowler.wickets_taken += 1

        # Record Moment Finder events & Wicket notifications
        if is_wicket:
            title = f"WICKET! {striker_name} ({wicket_type})"
            db.add(
                MatchEvent(
                    match_id=match_id,
                    seq=next_seq,
                    event_type="wicket",
                    title=title,
                    description=f"{bowler_name} dismisses {striker_name} on {over_number}.{ball_in_over}",
                )
            )
            db.add(
                Notification(
                    match_id=match_id,
                    notif_type="wicket",
                    title=title,
                    body=f"{innings.batting_team} {innings.runs}/{innings.wickets} ({format_overs(innings.legal_balls)} ov)",
                )
            )
        elif batter_runs == 6:
            db.add(
                MatchEvent(
                    match_id=match_id,
                    seq=next_seq,
                    event_type="six",
                    title=f"MAXIMUM! {striker_name} hits 6",
                    description=f"Smashed off {bowler_name} on {over_number}.{ball_in_over}",
                )
            )
        elif batter_runs == 4:
            db.add(
                MatchEvent(
                    match_id=match_id,
                    seq=next_seq,
                    event_type="four",
                    title=f"BOUNDARY! {striker_name} hits 4",
                    description=f"Driven off {bowler_name} on {over_number}.{ball_in_over}",
                )
            )

        await db.commit()
        await db.refresh(ball)

        # Score predictions if an over just completed
        if is_legal and innings.legal_balls % 6 == 0:
            await score_completed_over(db, match_id, innings.innings_number, over_number)

        event_payload = {
            "type": "ball",
            "id": ball.id,
            "match_id": match_id,
            "innings_number": ball.innings_number,
            "seq": ball.seq,
            "over_number": ball.over_number,
            "ball_number": ball.ball_number,
            "batter": ball.batter,
            "non_striker": ball.non_striker,
            "bowler": ball.bowler,
            "batter_runs": ball.batter_runs,
            "extras": ball.extras,
            "extra_type": ball.extra_type,
            "total_runs": ball.total_runs,
            "is_wicket": ball.is_wicket,
            "wicket_type": ball.wicket_type,
            "dismissed_player": ball.dismissed_player,
            "is_legal": ball.is_legal,
            "shot_angle": ball.shot_angle,
            "shot_distance": ball.shot_distance,
            "pitch_x": ball.pitch_x,
            "pitch_y": ball.pitch_y,
            "commentary": ball.commentary,
            "created_at": ball.created_at.isoformat(),
            "scoreboard": {
                "runs": innings.runs,
                "wickets": innings.wickets,
                "legal_balls": innings.legal_balls,
                "overs": format_overs(innings.legal_balls),
                "run_rate": calc_run_rate(innings.runs, innings.legal_balls),
                "innings_number": innings.innings_number,
                "batting_team": innings.batting_team,
                "bowling_team": innings.bowling_team,
                "target_runs": match.target_runs,
            },
        }

        # Broadcast immediately BEFORE async LLM enrichment
        await realtime_bus.publish(match_channel(match_id), event_payload)

        # Async non-blocking AI commentary enrichment
        asyncio.create_task(_enrich_ball_commentary_async(match_id, ball.id, ball_dict))

        # Single-compute telemetry fan-out (eliminates client REST thundering herd)
        if is_wicket or batter_runs >= 4 or (is_legal and innings.legal_balls % 6 == 0):
            asyncio.create_task(_publish_telemetry_async(match_id))

        return event_payload


async def _publish_telemetry_async(match_id: str) -> None:
    """Compute ML predictions, leaderboard, and moments once and fan out via WebSocket."""
    try:
        async with AsyncSessionLocal() as db:
            match = await db.get(Match, match_id)
            if match is None:
                return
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
                    .where(
                        Ball.match_id == match_id,
                        Ball.innings_number == match.current_innings,
                    )
                    .order_by(Ball.seq.desc())
                    .limit(12)
                )
            ).scalars().all()
            ml_data = ml_engine.predict(
                batting_team=match.batting_team,
                bowling_team=match.bowling_team,
                runs=innings.runs if innings else 0,
                wickets=innings.wickets if innings else 0,
                legal_balls=innings.legal_balls if innings else 0,
                overs_limit=match.overs_limit,
                target_runs=match.target_runs,
                recent_12_runs=sum(b.total_runs for b in recent_balls),
                recent_12_wickets=sum(1 for b in recent_balls if b.is_wicket),
            )
            lb_data = await get_leaderboard(db, match_id)
            events = (
                await db.execute(
                    select(MatchEvent)
                    .where(MatchEvent.match_id == match_id)
                    .order_by(MatchEvent.seq.desc())
                    .limit(30)
                )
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

            await realtime_bus.publish(
                match_channel(match_id),
                {
                    "type": "telemetry",
                    "match_id": match_id,
                    "ml": ml_data,
                    "leaderboard": lb_data,
                    "moments": {
                        "events": [
                            {
                                "id": e.id,
                                "seq": e.seq,
                                "event_type": e.event_type,
                                "title": e.title,
                                "description": e.description,
                                "created_at": e.created_at.isoformat(),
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
                                "created_at": n.created_at.isoformat(),
                            }
                            for n in notifications
                        ],
                    },
                },
            )
    except Exception as exc:
        logger.warning("telemetry_fanout_error", match_id=match_id, error=str(exc))


async def _enrich_ball_commentary_async(
    match_id: str,
    ball_id: int,
    ball_dict: dict[str, Any],
) -> None:
    """Persist AI commentary asynchronously without ever blocking live ball broadcast."""
    try:
        text, provider = await asyncio.to_thread(build_grounded_ball_commentary, ball_dict)
        async with AsyncSessionLocal() as db:
            db.add(
                AICommentary(
                    match_id=match_id,
                    ball_id=ball_id,
                    seq=ball_dict["seq"],
                    text=text,
                    provider=provider,
                )
            )
            if provider == "gemini":
                ball = await db.get(Ball, ball_id)
                if ball:
                    ball.commentary = text
            await db.commit()
    except Exception as exc:
        logger.warning("async_commentary_error", ball_id=ball_id, error=str(exc))


async def demo_simulator_loop(interval_seconds: float = 2.8) -> None:
    """Background loop driving the always-live 'demo' match indefinitely."""
    logger.info("demo_simulator_started", interval_seconds=interval_seconds)
    while True:
        try:
            async with AsyncSessionLocal() as db:
                await simulate_next_ball(db, "demo")
        except asyncio.CancelledError:
            logger.info("demo_simulator_stopped")
            break
        except Exception as exc:
            logger.error("demo_simulator_error", error=str(exc))
        await asyncio.sleep(interval_seconds)
