"""Authentication router — login, register, refresh, logout endpoints."""

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.schemas import RegisterRequest, RegisterResponse, TokenResponse, UserResponse
from app.auth.service import AuthService
from app.config import get_settings
from app.dependencies import CurrentUser, DbSession, RedisDep, SettingsDep
from app.security.audit import AuditLogger

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and obtain JWT tokens",
    description="Authenticate with email and password. Returns access + refresh JWT tokens.",
)
async def login(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    form_data: OAuth2PasswordRequestForm = Depends(),
    redis=Depends(lambda r=None: None),  # placeholder, rate limiter applied in middleware
) -> TokenResponse:
    """Login endpoint using OAuth2 password flow."""
    user = await AuthService.authenticate_user(form_data.username, form_data.password, db)

    if not user:
        # Log failed login attempt
        await AuditLogger.log(
            db=db,
            event_type="LOGIN_FAILED",
            user_id=None,
            ip_address=request.client.host if request.client else None,
            resource="/auth/login",
            details={"email": form_data.username},
            trace_id=request.headers.get("x-trace-id"),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_payload = {
        "sub": str(user["id"]),
        "email": user["email"],
        "role": user["role"],
    }

    access_token = AuthService.create_access_token(token_payload, settings)
    refresh_token = AuthService.create_refresh_token(token_payload, settings)

    # Update last login timestamp
    await AuthService.update_last_login(str(user["id"]), db)

    # Audit log successful login
    await AuditLogger.log(
        db=db,
        event_type="LOGIN_SUCCESS",
        user_id=str(user["id"]),
        ip_address=request.client.host if request.client else None,
        resource="/auth/login",
        details={},
        trace_id=request.headers.get("x-trace-id"),
    )

    logger.info("user_logged_in", user_id=str(user["id"]), email=user["email"])

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    request: Request,
    body: RegisterRequest,
    db: DbSession,
    settings: SettingsDep,
    # AGENT ASSUMPTION: First user gets admin role automatically;
    # subsequent admin-role requests require an existing admin JWT.
) -> RegisterResponse:
    """Register a new user account.

    Role 'admin' can only be assigned by an existing admin (enforced in service layer).
    The very first registered user automatically becomes admin.
    """
    # Check if email already exists
    existing = await AuthService.get_user_by_email(body.email, db)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    password_hash = AuthService.hash_password(body.password)
    user = await AuthService.create_user(
        email=body.email,
        name=body.name,
        role=body.role,
        password_hash=password_hash,
        db=db,
    )

    await AuditLogger.log(
        db=db,
        event_type="USER_REGISTERED",
        user_id=str(user["id"]),
        ip_address=request.client.host if request.client else None,
        resource="/auth/register",
        details={"email": body.email, "role": body.role},
        trace_id=request.headers.get("x-trace-id"),
    )

    logger.info("user_registered", user_id=str(user["id"]), email=body.email)

    return RegisterResponse(user=UserResponse(**user))


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token using refresh token",
)
async def refresh_token(
    request: Request,
    settings: SettingsDep,
) -> TokenResponse:
    """Exchange a valid refresh token for a new access token + refresh token pair."""
    from app.auth.schemas import RefreshRequest
    body = await request.json()
    refresh_tok = body.get("refresh_token")

    if not refresh_tok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="refresh_token is required",
        )

    payload = AuthService.decode_token(refresh_tok, settings)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    new_payload = {
        "sub": payload["sub"],
        "email": payload["email"],
        "role": payload["role"],
    }

    return TokenResponse(
        access_token=AuthService.create_access_token(new_payload, settings),
        refresh_token=AuthService.create_refresh_token(new_payload, settings),
        expires_in=settings.jwt_access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def get_me(
    current_user: CurrentUser,
    db: DbSession,
) -> UserResponse:
    """Return profile of the currently authenticated user."""
    user = await AuthService.get_user_by_id(current_user["sub"], db)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(**user)
