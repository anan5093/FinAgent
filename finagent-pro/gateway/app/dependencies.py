"""FastAPI dependency injection — shared dependencies for route handlers."""

from typing import Annotated, AsyncGenerator

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


# ── Settings ──────────────────────────────────────────────────────────────────

def get_settings_dep() -> Settings:
    """Dependency: returns the cached Settings instance."""
    return get_settings()


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


# ── Database ──────────────────────────────────────────────────────────────────

async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Dependency: yields an async SQLAlchemy session from the request-scope pool."""
    async_session_factory = request.app.state.async_session_factory
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


DbSession = Annotated[AsyncSession, Depends(get_db)]


# ── Redis ─────────────────────────────────────────────────────────────────────

async def get_redis(request: Request) -> Redis:
    """Dependency: returns the Redis client from app state."""
    return request.app.state.redis


RedisDep = Annotated[Redis, Depends(get_redis)]


# ── Authentication ────────────────────────────────────────────────────────────

async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    request: Request,
    settings: SettingsDep,
) -> dict:
    """Dependency: validates JWT token and returns the current user payload.

    Returns the decoded JWT claims dict with at minimum:
      - sub: user ID (UUID string)
      - role: user role (viewer / analyst / admin)
      - email: user email
    """
    from app.auth.service import AuthService

    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = AuthService.decode_token(token, settings)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


async def get_current_user_optional(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    settings: SettingsDep,
) -> dict | None:
    """Dependency: returns user payload if authenticated, or None if not."""
    if token is None:
        return None
    from app.auth.service import AuthService
    return AuthService.decode_token(token, settings)


CurrentUser = Annotated[dict, Depends(get_current_user)]
OptionalUser = Annotated[dict | None, Depends(get_current_user_optional)]


def require_role(*roles: str):
    """Dependency factory: raises 403 if user does not have one of the required roles."""
    async def _check_role(current_user: CurrentUser) -> dict:
        if current_user.get("role") not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required roles: {list(roles)}",
            )
        return current_user
    return _check_role
