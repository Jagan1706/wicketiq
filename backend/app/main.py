"""FastAPI application entry point for WicketIQ."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Response, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import select

from app.api.auth import router as auth_router
from app.api.engagement import router as engagement_router
from app.api.matches import router as matches_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.database.session import AsyncSessionLocal, init_db
from app.models.entities import Ball, Innings, Match
from app.services.realtime_bus import realtime_bus
from app.services.score_engine import calc_run_rate, format_overs
from app.simulator.engine import demo_simulator_loop, seed_initial_data
from app.websocket.hub import ws_hub

settings = get_settings()
configure_logging()


async def _fetch_missed_balls(match_id: str, since_seq: int) -> list[dict]:
    """Load all persisted balls with seq > since_seq for WebSocket reconnect replay."""
    async with AsyncSessionLocal() as db:
        match = await db.get(Match, match_id)
        if match is None:
            return []

        balls = (
            await db.execute(
                select(Ball)
                .where(Ball.match_id == match_id, Ball.seq > since_seq)
                .order_by(Ball.seq.asc())
            )
        ).scalars().all()

        innings_rows = (
            await db.execute(
                select(Innings).where(Innings.match_id == match_id)
            )
        ).scalars().all()
        innings_map = {inn.innings_number: inn for inn in innings_rows}

        events: list[dict] = []
        for b in balls:
            inn = innings_map.get(b.innings_number)
            events.append(
                {
                    "type": "ball",
                    "id": b.id,
                    "match_id": b.match_id,
                    "innings_number": b.innings_number,
                    "seq": b.seq,
                    "over_number": b.over_number,
                    "ball_number": b.ball_number,
                    "batter": b.batter,
                    "non_striker": b.non_striker,
                    "bowler": b.bowler,
                    "batter_runs": b.batter_runs,
                    "extras": b.extras,
                    "extra_type": b.extra_type,
                    "total_runs": b.total_runs,
                    "is_wicket": b.is_wicket,
                    "wicket_type": b.wicket_type,
                    "dismissed_player": b.dismissed_player,
                    "is_legal": b.is_legal,
                    "shot_angle": b.shot_angle,
                    "shot_distance": b.shot_distance,
                    "pitch_x": b.pitch_x,
                    "pitch_y": b.pitch_y,
                    "commentary": b.commentary,
                    "created_at": b.created_at.isoformat(),
                    "scoreboard": {
                        "runs": inn.runs if inn else 0,
                        "wickets": inn.wickets if inn else 0,
                        "legal_balls": inn.legal_balls if inn else 0,
                        "overs": format_overs(inn.legal_balls) if inn else "0.0",
                        "run_rate": calc_run_rate(inn.runs, inn.legal_balls) if inn else 0.0,
                        "innings_number": b.innings_number,
                        "batting_team": inn.batting_team if inn else match.batting_team,
                        "bowling_team": inn.bowling_team if inn else match.bowling_team,
                        "target_runs": match.target_runs,
                    },
                }
            )
        return events


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize DB, seed matches, connect Redis/PubSub, and start demo simulator."""
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)
    await realtime_bus.startup()

    sim_task = asyncio.create_task(demo_simulator_loop(interval_seconds=15.0))
    try:
        yield
    finally:
        sim_task.cancel()
        try:
            await sim_task
        except asyncio.CancelledError:
            pass
        await realtime_bus.shutdown()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="WicketIQ — The Intelligent Cricket Universe API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(matches_router)
app.include_router(engagement_router)


@app.get("/", tags=["health"])
async def root() -> dict[str, str]:
    """Return service overview and useful links."""
    return {
        "service": "WicketIQ API",
        "status": "ok",
        "docs": "/docs",
        "health": "/api/health",
        "matches": "/api/matches",
    }


@app.get("/api/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}


@app.get("/metrics", tags=["monitoring"])
async def prometheus_metrics() -> Response:
    """Expose Prometheus metrics."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    matchId: str = Query(default="demo"),
    since: int = Query(default=0, ge=0),
) -> None:
    """WebSocket endpoint with missed-ball replay and live ball/chat fan-out."""
    await ws_hub.handle_connection(
        websocket=websocket,
        match_id=matchId,
        since_seq=since,
        fetch_missed_balls=_fetch_missed_balls,
    )
