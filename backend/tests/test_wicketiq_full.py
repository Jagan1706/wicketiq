"""Comprehensive backend unit, contract, AI grounding, and 50-client WebSocket tests."""

import asyncio
import time
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.security import hash_password
from app.database.session import AsyncSessionLocal, init_db
from app.main import app
from app.models.entities import Ball, Match, User
from app.services.score_engine import bucket_for_runs, calc_run_rate, format_overs, score_prediction
from app.simulator.engine import seed_initial_data, simulate_next_ball


@pytest_asyncio.fixture(scope="module", autouse=True)
async def setup_test_db() -> AsyncGenerator[None, None]:
    """Ensure DB tables exist and initial seed data is present."""
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)
    yield


def test_score_engine_unit() -> None:
    """Verify overs formatting, run rate, and prediction scoring math."""
    assert format_overs(0) == "0.0"
    assert format_overs(6) == "1.0"
    assert format_overs(13) == "2.1"
    assert calc_run_rate(60, 36) == 10.0
    assert bucket_for_runs(0) == "0-5"
    assert bucket_for_runs(5) == "0-5"
    assert bucket_for_runs(6) == "6-10"
    assert bucket_for_runs(10) == "6-10"
    assert bucket_for_runs(11) == "11+"
    assert score_prediction("0-5", "0-5") == 10
    assert score_prediction("0-5", "6-10") == 3
    assert score_prediction("0-5", "11+") == 0
    assert score_prediction("11+", "6-10") == 3


@pytest.mark.asyncio
async def test_auth_rbac_predictions_chat_ai_and_simulator() -> None:
    """Verify full API contract, RBAC, predictions, chat rate limit & moderation, and CricketGPT."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health
        r = await client.get("/api/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}

        # 2. Signup fan user
        unique_email = f"fan_{int(time.time() * 1000)}@wicketiq.ai"
        r = await client.post(
            "/api/auth/signup",
            json={"email": unique_email, "password": "secret123", "name": "Test Fan"},
        )
        assert r.status_code == 201
        fan_data = r.json()
        assert "token" in fan_data
        assert fan_data["user"]["role"] == "fan"
        fan_headers = {"Authorization": f"Bearer {fan_data['token']}"}

        # 3. Login admin
        r = await client.post(
            "/api/auth/login",
            json={"email": "admin@wicketiq.ai", "password": "admin123"},
        )
        assert r.status_code == 200
        admin_headers = {"Authorization": f"Bearer {r.json()['token']}"}

        # 4. RBAC: fan blocked from /simulate (403), unauthenticated (401), admin allowed (200)
        r_unauth = await client.post("/api/matches/demo/simulate")
        assert r_unauth.status_code == 401

        r_fan = await client.post("/api/matches/demo/simulate", headers=fan_headers)
        assert r_fan.status_code == 403

        r_sim = await client.post(
            "/api/matches/demo/simulate",
            headers=admin_headers,
            json={"count": 2},
        )
        assert r_sim.status_code == 200
        sim_events = r_sim.json()["events"]
        assert len(sim_events) == 2
        assert sim_events[1]["seq"] == sim_events[0]["seq"] + 1

        # 5. Balls since={seq}
        first_seq = sim_events[0]["seq"]
        r_balls = await client.get(f"/api/matches/demo/balls?since={first_seq - 1}")
        assert r_balls.status_code == 200
        balls = r_balls.json()["balls"]
        assert len(balls) >= 2
        assert [b["seq"] for b in balls] == sorted(b["seq"] for b in balls)

        # 6. Predictions: submit for a future over on ind-eng-2026
        r_match = await client.get("/api/matches/ind-eng-2026")
        assert r_match.status_code == 200
        m_info = r_match.json()
        cur_inn = m_info["current_innings"]

        r_pred = await client.post(
            "/api/matches/ind-eng-2026/predictions",
            headers=fan_headers,
            json={"innings": cur_inn, "over": 15, "bucket": "6-10"},
        )
        assert r_pred.status_code == 201

        # Duplicate prediction -> 409
        r_dup = await client.post(
            "/api/matches/ind-eng-2026/predictions",
            headers=fan_headers,
            json={"innings": cur_inn, "over": 15, "bucket": "0-5"},
        )
        assert r_dup.status_code == 409

        # Locked over (after simulating 1 ball in over 1) -> 400
        await client.post("/api/matches/ind-eng-2026/simulate", headers=admin_headers)
        r_locked = await client.post(
            "/api/matches/ind-eng-2026/predictions",
            headers=fan_headers,
            json={"innings": cur_inn, "over": 1, "bucket": "0-5"},
        )
        assert r_locked.status_code == 400

        # Leaderboard
        r_lb = await client.get("/api/matches/demo/leaderboard")
        assert r_lb.status_code == 200
        assert isinstance(r_lb.json(), list)

        # 7. Chat moderation (HTTP 422 on abuse) & Rate limit (5 msgs / 10s -> 429)
        r_abuse = await client.post(
            "/api/matches/ind-eng-2026/chat",
            headers=fan_headers,
            json={"text": "You are a total idiot and asshole!"},
        )
        assert r_abuse.status_code == 422

        for i in range(5):
            r_ok = await client.post(
                "/api/matches/demo/chat",
                headers=fan_headers,
                json={"text": f"What a match! #{i}"},
            )
            assert r_ok.status_code == 201

        r_rl = await client.post(
            "/api/matches/demo/chat",
            headers=fan_headers,
            json={"text": "6th message in 10 seconds"},
        )
        assert r_rl.status_code == 429

        # 8. CricketGPT grounded Q&A + refusal
        r_ask_score = await client.post(
            "/api/matches/demo/ask",
            json={"question": "What is the current score and run rate?"},
        )
        assert r_ask_score.status_code == 200
        assert "answer" in r_ask_score.json()
        assert r_ask_score.json()["grounded"] is True

        r_ask_refuse = await client.post(
            "/api/matches/demo/ask",
            json={"question": "What is the weather tomorrow and player salary?"},
        )
        assert r_ask_refuse.status_code == 200
        assert "cannot answer" in r_ask_refuse.json()["answer"].lower()

        # 9. ML Predictions & Intelligence & Moments
        r_ml = await client.get("/api/matches/demo/ml-predictions")
        assert r_ml.status_code == 200
        assert "win_probability" in r_ml.json()
        assert "disclaimer" in r_ml.json()

        r_intel = await client.get("/api/matches/demo/intelligence")
        assert r_intel.status_code == 200
        assert "batting" in r_intel.json()

        r_moments = await client.get("/api/matches/demo/moments")
        assert r_moments.status_code == 200
        assert "events" in r_moments.json()


def test_websocket_replay_and_50_concurrent_clients() -> None:
    """Verify WebSocket missed-ball replay and 50 concurrent clients receiving a live ball < 1s."""
    with TestClient(app) as client:
        # Login admin and simulate 3 balls so there is history
        login_res = client.post(
            "/api/auth/login",
            json={"email": "admin@wicketiq.ai", "password": "admin123"},
        )
        admin_headers = {"Authorization": f"Bearer {login_res.json()['token']}"}
        sim_res = client.post(
            "/api/matches/demo/simulate",
            headers=admin_headers,
            json={"count": 3},
        )
        last_seq = sim_res.json()["events"][-1]["seq"]
        replay_from = max(0, last_seq - 2)

        # 1. Reconnect replay test
        with client.websocket_connect(f"/ws?matchId=demo&since={replay_from}") as ws:
            replayed = []
            for _ in range(2):
                msg = ws.receive_json()
                assert msg["type"] == "ball"
                replayed.append(msg["seq"])
            assert replayed == [replay_from + 1, replay_from + 2]

        # 2. 50 concurrent WebSocket clients receiving a live ball within 1s
        connections = []
        try:
            for _ in range(50):
                ws = client.websocket_connect(f"/ws?matchId=demo&since={last_seq}")
                connections.append(ws.__enter__())

            t0 = time.perf_counter()
            live_sim = client.post(
                "/api/matches/demo/simulate",
                headers=admin_headers,
                json={"count": 1},
            )
            expected_seq = live_sim.json()["events"][0]["seq"]

            for ws in connections:
                msg = ws.receive_json()
                while msg.get("type") != "ball":
                    msg = ws.receive_json()
                assert msg["type"] == "ball"
                assert msg["seq"] == expected_seq

            elapsed = time.perf_counter() - t0
            assert elapsed < 1.0, f"50-client fan-out took {elapsed:.3f}s (>= 1.0s)"
        finally:
            for ws in connections:
                ws.__exit__(None, None, None)
