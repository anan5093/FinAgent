"""FinAgent Gateway — FastAPI application entry point."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from redis.asyncio import ConnectionPool, Redis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.router import router as auth_router
from app.config import get_settings
from app.documents.router import router as documents_router
from app.middleware.logging import StructuredLoggingMiddleware
from app.news.router import router as news_router
from app.portfolio.router import router as portfolio_router
from app.research.router import router as research_router

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan — runs setup before startup and teardown on shutdown."""
    settings = get_settings()

    # ── Initialize database connection pool ───────────────────────────────────
    engine = create_async_engine(
        settings.database_url,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        echo=settings.app_debug,
    )
    async_session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )
    app.state.engine = engine
    app.state.async_session_factory = async_session_factory
    logger.info("database_pool_initialized")

    # ── Initialize Redis connection pool ──────────────────────────────────────
    redis_pool = ConnectionPool.from_url(
        settings.redis_url,
        decode_responses=True,
        max_connections=50,
    )
    redis_client = Redis(connection_pool=redis_pool)
    app.state.redis = redis_client
    logger.info("redis_pool_initialized")

    # ── Configure OpenTelemetry (if endpoint configured) ──────────────────────
    if settings.otel_exporter_otlp_endpoint:
        try:
            from opentelemetry import trace
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor

            resource = Resource.create({"service.name": settings.otel_service_name})
            provider = TracerProvider(resource=resource)
            exporter = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)
            provider.add_span_processor(BatchSpanProcessor(exporter))
            trace.set_tracer_provider(provider)
            logger.info("otel_tracing_initialized", endpoint=settings.otel_exporter_otlp_endpoint)
        except Exception as exc:
            # AGENT ASSUMPTION: OTel init failure should not block gateway startup
            logger.warning("otel_init_failed", error=str(exc))

    logger.info("gateway_startup_complete", env=settings.app_env)

    yield  # Application runs here

    # ── Teardown ──────────────────────────────────────────────────────────────
    await redis_client.aclose()
    await engine.dispose()
    logger.info("gateway_shutdown_complete")


def create_app() -> FastAPI:
    """Application factory."""
    settings = get_settings()

    app = FastAPI(
        title="FinAgent Pro API Gateway",
        description=(
            "Enterprise Agentic Financial Intelligence Platform — API Gateway. "
            "Single entry point for all client requests."
        ),
        version="0.1.0",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url="/redoc" if settings.app_env != "production" else None,
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    # AGENT ASSUMPTION: Allow all origins in development; restrict in production
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.app_env == "development" else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Structured logging middleware ─────────────────────────────────────────
    app.add_middleware(StructuredLoggingMiddleware)

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
    app.include_router(research_router, prefix="/api/v1/research", tags=["Research"])
    app.include_router(portfolio_router, prefix="/api/v1/portfolio", tags=["Portfolio"])
    app.include_router(documents_router, prefix="/api/v1/documents", tags=["Documents"])
    app.include_router(news_router, prefix="/api/v1/news", tags=["News"])

    # ── Prometheus metrics ────────────────────────────────────────────────────
    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        should_respect_env_var=True,
        should_instrument_requests_inprogress=True,
    ).instrument(app).expose(app, endpoint="/metrics")

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get("/health", tags=["System"], summary="Health check")
    async def health_check():
        return {"status": "ok", "service": "finagent-gateway", "version": "0.1.0"}

    # ── Global exception handler ──────────────────────────────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request, exc):
        logger.error("unhandled_exception", error=str(exc), path=str(request.url))
        return JSONResponse(
            status_code=500,
            content={"error": "Internal server error", "code": "INTERNAL_ERROR"},
        )

    return app


app = create_app()
