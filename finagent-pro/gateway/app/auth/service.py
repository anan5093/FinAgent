"""Authentication service — password hashing, JWT creation and validation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from jose import JWTError, jwt
import bcrypt

# Monkeypatch bcrypt for passlib compatibility in newer python/bcrypt versions
if not hasattr(bcrypt, "__about__"):
    class About:
        __version__ = getattr(bcrypt, "__version__", "4.0.0")
    bcrypt.__about__ = About

_original_hashpw = bcrypt.hashpw
def _patched_hashpw(password, salt):
    if isinstance(password, str):
        password_bytes = password.encode("utf-8")
    else:
        password_bytes = password
    if len(password_bytes) > 72:
        password_bytes = password_bytes[:72]
    return _original_hashpw(password_bytes, salt)
bcrypt.hashpw = _patched_hashpw

_original_checkpw = bcrypt.checkpw
def _patched_checkpw(password, hashed_password):
    if isinstance(password, str):
        password_bytes = password.encode("utf-8")
    else:
        password_bytes = password
    if len(password_bytes) > 72:
        password_bytes = password_bytes[:72]
    return _original_checkpw(password_bytes, hashed_password)
bcrypt.checkpw = _patched_checkpw

from passlib.context import CryptContext
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings

# bcrypt context for password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """Stateless auth service — all methods are class or static methods."""

    # ── Password hashing ──────────────────────────────────────────────────────

    @staticmethod
    def hash_password(plain_password: str) -> str:
        """Hash a plain-text password using bcrypt."""
        return pwd_context.hash(plain_password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify a plain-text password against a bcrypt hash."""
        return pwd_context.verify(plain_password, hashed_password)

    # ── JWT token creation ────────────────────────────────────────────────────

    @staticmethod
    def create_access_token(payload: dict[str, Any], settings: Settings) -> str:
        """Create a signed JWT access token.

        Args:
            payload: Claims to include (must contain 'sub', 'email', 'role').
            settings: Application settings for secret key and TTL.

        Returns:
            Signed JWT string.
        """
        data = payload.copy()
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )
        data.update({"exp": expire, "type": "access"})
        return jwt.encode(data, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    @staticmethod
    def create_refresh_token(payload: dict[str, Any], settings: Settings) -> str:
        """Create a signed JWT refresh token with longer TTL."""
        data = payload.copy()
        expire = datetime.now(timezone.utc) + timedelta(
            days=settings.jwt_refresh_token_expire_days
        )
        data.update({"exp": expire, "type": "refresh"})
        return jwt.encode(data, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    @staticmethod
    def decode_token(token: str, settings: Settings) -> dict[str, Any] | None:
        """Decode and validate a JWT token.

        Returns the payload dict on success, or None if invalid/expired.
        """
        try:
            payload = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm],
            )
            return payload
        except JWTError:
            return None

    # ── Database operations ───────────────────────────────────────────────────

    @staticmethod
    async def get_user_by_email(email: str, db: AsyncSession) -> dict | None:
        """Fetch a user record by email from the database.

        Returns a dict with user fields or None if not found.
        """
        from sqlalchemy import text
        result = await db.execute(
            text(
                "SELECT id, email, name, role, password_hash, is_active, "
                "created_at, last_login FROM users WHERE email = :email"
            ),
            {"email": email},
        )
        row = result.mappings().first()
        return dict(row) if row else None

    @staticmethod
    async def get_user_by_id(user_id: str, db: AsyncSession) -> dict | None:
        """Fetch a user record by UUID."""
        from sqlalchemy import text
        result = await db.execute(
            text(
                "SELECT id, email, name, role, password_hash, is_active, "
                "created_at, last_login FROM users WHERE id = :user_id"
            ),
            {"user_id": user_id},
        )
        row = result.mappings().first()
        return dict(row) if row else None

    @staticmethod
    async def create_user(
        email: str,
        name: str | None,
        role: str,
        password_hash: str,
        db: AsyncSession,
    ) -> dict:
        """Insert a new user into the database and return the created record."""
        from sqlalchemy import text
        result = await db.execute(
            text(
                "INSERT INTO users (email, name, role, password_hash) "
                "VALUES (:email, :name, :role, :password_hash) "
                "RETURNING id, email, name, role, is_active, created_at, last_login"
            ),
            {"email": email, "name": name, "role": role, "password_hash": password_hash},
        )
        await db.commit()
        row = result.mappings().first()
        return dict(row)

    @staticmethod
    async def update_last_login(user_id: str, db: AsyncSession) -> None:
        """Update the last_login timestamp for the given user."""
        from sqlalchemy import text
        await db.execute(
            text("UPDATE users SET last_login = NOW() WHERE id = :user_id"),
            {"user_id": user_id},
        )
        await db.commit()

    @staticmethod
    async def authenticate_user(
        email: str, password: str, db: AsyncSession
    ) -> dict | None:
        """Authenticate a user by email and password.

        Returns the user record dict on success, or None on failure.
        """
        user = await AuthService.get_user_by_email(email, db)
        if not user:
            return None
        if not user.get("is_active"):
            return None
        if not AuthService.verify_password(password, user["password_hash"]):
            return None
        return user
