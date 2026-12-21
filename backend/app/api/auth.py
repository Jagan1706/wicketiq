"""Authentication and user profile endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database.session import get_db
from app.models.entities import Achievement, User
from app.schemas.contracts import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    SignupRequest,
    UserOut,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    payload: SignupRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    """Register a new fan account. Role is always enforced server-side as 'fan'."""
    existing = (
        await db.execute(select(User).where(User.email == payload.email))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        email=payload.email,
        name=payload.name.strip(),
        hashed_password=hash_password(payload.password),
        role="fan",
        favorite_team=payload.favorite_team,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user.id, user.role)
    refresh = create_refresh_token(user.id, user.role)
    return AuthResponse(token=token, refresh_token=refresh, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    """Authenticate user with email and password and issue JWT tokens."""
    user = (
        await db.execute(select(User).where(User.email == payload.email))
    ).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(user.id, user.role)
    refresh = create_refresh_token(user.id, user.role)
    return AuthResponse(token=token, refresh_token=refresh, user=UserOut.model_validate(user))


@router.post("/refresh", response_model=AuthResponse)
async def refresh_token(
    payload: RefreshRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthResponse:
    """Exchange a valid refresh token for a new access token."""
    decoded = decode_token(payload.refresh_token)
    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    user = await db.get(User, decoded.get("sub"))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    token = create_access_token(user.id, user.role)
    new_refresh = create_refresh_token(user.id, user.role)
    return AuthResponse(token=token, refresh_token=new_refresh, user=UserOut.model_validate(user))


@router.get("/me")
async def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Return authenticated user profile and earned achievements."""
    achievements = (
        await db.execute(
            select(Achievement).where(Achievement.user_id == current_user.id)
        )
    ).scalars().all()
    return {
        "user": UserOut.model_validate(current_user),
        "achievements": [
            {
                "code": a.code,
                "name": a.name,
                "description": a.description,
                "awarded_at": a.awarded_at,
            }
            for a in achievements
        ],
    }
