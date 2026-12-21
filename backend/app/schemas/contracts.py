"""Pydantic schemas matching WicketIQ & Assessment API contracts."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator


# --- Auth ---
class SignupRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    name: str = Field(..., min_length=1, max_length=120)
    favorite_team: str | None = Field(default=None, max_length=64)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Invalid email format")
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str
    favorite_team: str | None = None

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    token: str
    refresh_token: str | None = None
    user: UserOut


# --- Matches & Balls ---
class InningsOut(BaseModel):
    innings_number: int
    batting_team: str
    bowling_team: str
    runs: int
    wickets: int
    legal_balls: int
    overs: str
    run_rate: float
    extras: int
    is_completed: bool


class MatchSummaryOut(BaseModel):
    id: str
    title: str
    team_a: str
    team_b: str
    team_a_short: str
    team_b_short: str
    venue: str
    overs_limit: int
    status: str
    current_innings: int
    batting_team: str
    bowling_team: str
    target_runs: int | None = None
    latest_seq: int = 0
    innings: list[InningsOut] = []


class BallOut(BaseModel):
    id: int
    match_id: str
    innings_number: int
    seq: int
    over_number: int
    ball_number: int
    batter: str
    non_striker: str
    bowler: str
    batter_runs: int
    extras: int
    extra_type: str | None = None
    total_runs: int
    is_wicket: bool
    wicket_type: str | None = None
    dismissed_player: str | None = None
    is_legal: bool
    shot_angle: float
    shot_distance: float
    pitch_x: float
    pitch_y: float
    commentary: str
    created_at: datetime

    model_config = {"from_attributes": True}


class BallsResponse(BaseModel):
    balls: list[BallOut]


# --- Predictions ---
class PredictionRequest(BaseModel):
    innings: int = Field(..., ge=1, le=2)
    over: int = Field(..., ge=1, le=50)
    bucket: Literal["0-5", "6-10", "11+"]


class PredictionOut(BaseModel):
    id: int
    match_id: str
    innings_number: int
    over_number: int
    bucket: str
    points_awarded: int | None = None
    is_scored: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: str
    name: str
    total_points: int
    exact_hits: int
    adjacent_hits: int
    total_predictions: int


# --- Chat ---
class ChatRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)
    team_flair: str | None = Field(default=None, max_length=20)


class ChatReactionRequest(BaseModel):
    emoji: Literal["🔥", "🏏", "👏", "😱", "💚"]


class ChatMessageOut(BaseModel):
    id: int
    match_id: str
    user_id: str
    user_name: str
    team_flair: str | None = None
    text: str
    reactions: dict[str, int] = {}
    created_at: datetime


# --- AI / CricketGPT ---
class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=400)


class AskResponse(BaseModel):
    answer: str
    grounded: bool = True
    sources: list[str] = []


# --- Simulate ---
class SimulateRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=24)
