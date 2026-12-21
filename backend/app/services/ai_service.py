"""Grounded Gemini AI service for commentary, CricketGPT Q&A, summaries, and moderation."""

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import logger
from app.models.entities import Ball, Innings, Match, PlayerStat
from app.services.realtime_bus import realtime_bus
from app.services.score_engine import calc_run_rate, format_overs

settings = get_settings()

# Deterministic abuse / profanity / hate-speech filter (sub-ms, zero false negatives on obvious abuse)
ABUSIVE_PATTERNS = [
    r"\bf+u+c+k+\b",
    r"\bs+h+i+t+\b",
    r"\bb+i+t+c+h+\b",
    r"\ba+s+s+h+o+l+e+\b",
    r"\bb+a+s+t+a+r+d+\b",
    r"\bi+d+i+o+t+\b",
    r"\bm+o+r+o+n+\b",
    r"\bd+u+m+b+a+s+s+\b",
    r"\bc+u+n+t+\b",
    r"\bs+l+u+t+\b",
    r"\bw+h+o+r+e+\b",
    r"\bk+i+l+l+\s+y+o+u+r+s+e+l+f+\b",
    r"\bchutiya\b",
    r"\bmadarchod\b",
    r"\bbhenchod\b",
    r"\bharami\b",
    r"\bloser\s+scum\b",
]
_ABUSE_REGEX = re.compile("|".join(ABUSIVE_PATTERNS), re.IGNORECASE)


def _get_gemini_client() -> Any | None:
    """Return google-genai client if GEMINI_API_KEY is configured."""
    if not settings.gemini_api_key or settings.gemini_api_key.startswith("your-"):
        return None
    try:
        from google import genai

        return genai.Client(api_key=settings.gemini_api_key)
    except Exception as exc:
        logger.warning("gemini_client_init_failed", error=str(exc))
        return None


async def moderate_chat_message(text: str) -> tuple[bool, str]:
    """Check if a chat message is abusive. Returns (is_abusive, reason)."""
    if _ABUSE_REGEX.search(text):
        return True, "Abusive or offensive language detected"

    client = _get_gemini_client()
    if client is not None:
        try:
            prompt = (
                "You are a sports chat moderator. Reply with ONLY 'SAFE' or 'ABUSIVE'. "
                "Mark ABUSIVE if the message contains hate speech, slurs, harassment, threats, or severe profanity.\n"
                f"Message: {text}"
            )
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
            )
            verdict = (resp.text or "").strip().upper()
            if "ABUSIVE" in verdict:
                return True, "Flagged by AI moderation"
        except Exception as exc:
            logger.warning("gemini_moderation_fallback", error=str(exc))

    return False, "clean"


def build_grounded_ball_commentary(ball_data: dict[str, Any]) -> tuple[str, str]:
    """Generate one-line commentary strictly from verified ball data."""
    batter = ball_data["batter"]
    bowler = ball_data["bowler"]
    runs = ball_data["batter_runs"]
    extra_type = ball_data.get("extra_type")
    is_wicket = ball_data["is_wicket"]
    wicket_type = ball_data.get("wicket_type") or "out"
    over_num = ball_data["over_number"]
    ball_num = ball_data["ball_number"]

    client = _get_gemini_client()
    if client is not None:
        try:
            prompt = (
                "Write ONE punchy cricket commentary sentence (max 22 words) using ONLY these exact facts. "
                "Do not add any stats not listed:\n"
                f"Over {over_num}.{ball_num}, Bowler: {bowler}, Batter: {batter}, "
                f"Batter runs: {runs}, Extra: {extra_type or 'none'}, Wicket: {is_wicket} ({wicket_type})."
            )
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
            )
            line = (resp.text or "").strip().replace("\n", " ")
            if line:
                return line, "gemini"
        except Exception:
            pass

    # Deterministic grounded commentary
    if is_wicket:
        return (
            f"WICKET! {bowler} strikes — {batter} is {wicket_type}!",
            "grounded-fallback",
        )
    if extra_type == "wide":
        return f"Wide down the leg side from {bowler}, 1 extra added.", "grounded-fallback"
    if extra_type == "noball":
        return (
            f"No-ball by {bowler}! {batter} picks up {runs} off the bat plus the extra.",
            "grounded-fallback",
        )
    if runs == 6:
        return f"SIX! {batter} launches {bowler} high over the ropes!", "grounded-fallback"
    if runs == 4:
        return f"FOUR! Crisp boundary by {batter} off {bowler}!", "grounded-fallback"
    if runs == 0:
        return f"Dot ball. {bowler} keeps {batter} quiet on {over_num}.{ball_num}.", "grounded-fallback"
    return f"{batter} works {bowler} away for {runs} run{'s' if runs > 1 else ''}.", "grounded-fallback"


async def gather_verified_match_facts(db: AsyncSession, match_id: str) -> dict[str, Any]:
    """Query PostgreSQL/SQLite for verified, exact match statistics."""
    match = await db.get(Match, match_id)
    if match is None:
        return {}

    innings_rows = (
        await db.execute(
            select(Innings)
            .where(Innings.match_id == match_id)
            .order_by(Innings.innings_number.asc())
        )
    ).scalars().all()

    players = (
        await db.execute(
            select(PlayerStat).where(PlayerStat.match_id == match_id)
        )
    ).scalars().all()

    recent_balls = (
        await db.execute(
            select(Ball)
            .where(Ball.match_id == match_id)
            .order_by(Ball.seq.desc())
            .limit(6)
        )
    ).scalars().all()

    batters = sorted(
        [p for p in players if p.balls_faced > 0 or p.runs_scored > 0],
        key=lambda p: (-p.runs_scored, p.balls_faced),
    )
    bowlers = sorted(
        [p for p in players if p.overs_bowled_balls > 0],
        key=lambda p: (-p.wickets_taken, p.runs_conceded),
    )

    innings_facts = [
        {
            "innings_number": inn.innings_number,
            "batting_team": inn.batting_team,
            "bowling_team": inn.bowling_team,
            "score": f"{inn.runs}/{inn.wickets}",
            "runs": inn.runs,
            "wickets": inn.wickets,
            "overs": format_overs(inn.legal_balls),
            "run_rate": calc_run_rate(inn.runs, inn.legal_balls),
            "extras": inn.extras,
            "is_completed": inn.is_completed,
        }
        for inn in innings_rows
    ]

    return {
        "match_id": match.id,
        "title": match.title,
        "venue": match.venue,
        "status": match.status,
        "current_innings": match.current_innings,
        "batting_team": match.batting_team,
        "bowling_team": match.bowling_team,
        "target_runs": match.target_runs,
        "innings": innings_facts,
        "top_scorers": [
            {
                "name": p.player_name,
                "team": p.team,
                "runs": p.runs_scored,
                "balls": p.balls_faced,
                "fours": p.fours,
                "sixes": p.sixes,
                "strike_rate": round((p.runs_scored * 100) / p.balls_faced, 1)
                if p.balls_faced > 0
                else 0.0,
            }
            for p in batters[:5]
        ],
        "top_bowlers": [
            {
                "name": p.player_name,
                "team": p.team,
                "wickets": p.wickets_taken,
                "runs_conceded": p.runs_conceded,
                "overs": format_overs(p.overs_bowled_balls),
                "economy": calc_run_rate(p.runs_conceded, p.overs_bowled_balls),
            }
            for p in bowlers[:5]
        ],
        "recent_balls": [
            {
                "seq": b.seq,
                "over": f"{b.over_number}.{b.ball_number}",
                "batter": b.batter,
                "bowler": b.bowler,
                "total_runs": b.total_runs,
                "is_wicket": b.is_wicket,
                "commentary": b.commentary,
            }
            for b in reversed(recent_balls)
        ],
    }


async def answer_match_question(
    db: AsyncSession,
    match_id: str,
    question: str,
) -> dict[str, Any]:
    """Answer fan questions strictly from stored match data; refuse unanswerable ones."""
    facts = await gather_verified_match_facts(db, match_id)
    if not facts:
        return {
            "answer": "I cannot answer that because no match data was found for this match ID.",
            "grounded": True,
            "sources": [],
        }

    latest_seq = facts["recent_balls"][-1]["seq"] if facts["recent_balls"] else 0
    cache_key = f"ask:{match_id}:{latest_seq}:{question.strip().lower()}"
    cached = await realtime_bus.get_cached(cache_key)
    if cached:
        return cached

    q_lower = question.lower()
    # Guardrail against off-topic / ungrounded questions
    unanswerable_keywords = [
        "weather",
        "ticket",
        "salary",
        "net worth",
        "wife",
        "married",
        "bitcoin",
        "stock",
        "president",
        "tomorrow",
        "next match",
        "ipl auction",
    ]
    if any(kw in q_lower for kw in unanswerable_keywords):
        result = {
            "answer": (
                "I cannot answer that from the available match data. "
                "I only have verified live match statistics, player scores, bowling figures, and ball-by-ball events."
            ),
            "grounded": True,
            "sources": ["match_db"],
        }
        await realtime_bus.set_cached(cache_key, result, ttl_seconds=60)
        return result

    client = _get_gemini_client()
    if client is not None:
        try:
            prompt = (
                "You are CricketGPT, a strictly grounded cricket analyst. "
                "Answer the user's question using ONLY the verified JSON match data below. "
                "NEVER invent any statistic, player, or number not present in the JSON. "
                "If the JSON does not contain enough information to answer, explicitly refuse and say what data is unavailable.\n\n"
                f"VERIFIED_MATCH_DATA:\n{facts}\n\n"
                f"QUESTION: {question}"
            )
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
            )
            ans = (resp.text or "").strip()
            if ans:
                result = {
                    "answer": ans,
                    "grounded": True,
                    "sources": ["postgresql_verified_stats", "gemini"],
                }
                await realtime_bus.set_cached(cache_key, result, ttl_seconds=20)
                return result
        except Exception as exc:
            logger.warning("gemini_ask_fallback", error=str(exc))

    # Deterministic grounded Q&A fallback
    answer = _deterministic_grounded_answer(facts, q_lower)
    result = {
        "answer": answer,
        "grounded": True,
        "sources": ["verified_match_stats"],
    }
    await realtime_bus.set_cached(cache_key, result, ttl_seconds=15)
    return result


def _deterministic_grounded_answer(facts: dict[str, Any], q_lower: str) -> str:
    """Compute an exact, zero-hallucination answer from verified match facts."""
    innings = facts.get("innings", [])
    current_inn = innings[-1] if innings else None

    if "top scorer" in q_lower or "most runs" in q_lower or "highest scorer" in q_lower or "leading run" in q_lower:
        top = facts.get("top_scorers", [])
        if not top:
            return "No batting runs have been recorded yet in this match."
        leader = top[0]
        return (
            f"The top scorer so far is {leader['name']} ({leader['team']}) with "
            f"{leader['runs']} runs off {leader['balls']} balls "
            f"({leader['fours']} fours, {leader['sixes']} sixes, SR {leader['strike_rate']})."
        )

    if "wicket" in q_lower or "top bowler" in q_lower or "best bowler" in q_lower or "most wickets" in q_lower:
        bowlers = facts.get("top_bowlers", [])
        if not bowlers:
            return "No bowling figures have been recorded yet in this match."
        best = bowlers[0]
        return (
            f"The leading bowler is {best['name']} ({best['team']}) with "
            f"{best['wickets']} wicket(s) for {best['runs_conceded']} runs in {best['overs']} overs "
            f"(Economy {best['economy']})."
        )

    if "score" in q_lower or "situation" in q_lower or "run rate" in q_lower or "overs" in q_lower or "target" in q_lower:
        if not current_inn:
            return "No deliveries have been bowled yet in this match."
        target_note = f" Target is {facts['target_runs']}." if facts.get("target_runs") else ""
        return (
            f"{current_inn['batting_team']} are {current_inn['score']} in {current_inn['overs']} overs "
            f"(Run Rate: {current_inn['run_rate']}) against {current_inn['bowling_team']}.{target_note}"
        )

    if "last ball" in q_lower or "recent" in q_lower or "happened" in q_lower:
        recent = facts.get("recent_balls", [])
        if not recent:
            return "No deliveries have been bowled yet."
        last = recent[-1]
        return f"On ball {last['over']} (seq #{last['seq']}): {last['commentary']}"

    if "who" in q_lower or "summary" in q_lower or "match" in q_lower:
        if not current_inn:
            return f"{facts['title']} at {facts['venue']} is {facts['status']}, awaiting the first ball."
        top = facts.get("top_scorers", [])
        top_str = f" Top scorer: {top[0]['name']} ({top[0]['runs']}*)." if top else ""
        return (
            f"{facts['title']} ({facts['venue']}): {current_inn['batting_team']} are "
            f"{current_inn['score']} ({current_inn['overs']} ov, RR {current_inn['run_rate']}).{top_str}"
        )

    return (
        "I cannot answer that specific question from the stored match data. "
        "Ask me about the current score, run rate, top scorer, leading bowler, target, or recent balls."
    )


def build_innings_highlights(
    innings_num: int,
    batting_team: str,
    runs: int,
    wickets: int,
    legal_balls: int,
    top_scorers: list[dict[str, Any]],
    top_bowlers: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Generate 3 grounded innings highlights when an innings concludes."""
    overs = format_overs(legal_balls)
    rr = calc_run_rate(runs, legal_balls)
    highlights = [
        {
            "category": "innings_total",
            "headline": f"{batting_team} posted {runs}/{wickets} in {overs} overs",
            "summary": f"Finished at a run rate of {rr} runs per over.",
        }
    ]
    if top_scorers:
        b = top_scorers[0]
        highlights.append(
            {
                "category": "batting_star",
                "headline": f"{b['name']} led with {b['runs']} ({b['balls']})",
                "summary": f"Hit {b['fours']} fours and {b['sixes']} sixes at a strike rate of {b['strike_rate']}.",
            }
        )
    if top_bowlers:
        bw = top_bowlers[0]
        highlights.append(
            {
                "category": "bowling_star",
                "headline": f"{bw['name']} took {bw['wickets']}/{bw['runs_conceded']}",
                "summary": f"Bowled {bw['overs']} overs at an economy of {bw['economy']}.",
            }
        )
    return highlights[:3]
