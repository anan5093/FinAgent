# FinAgent Gateway

The API Gateway is the single entry point for all FinAgent Pro client requests. It handles:

- **Authentication** — JWT-based login, registration, and token refresh
- **Authorization** — Role-based access control (viewer / analyst / admin)
- **Rate Limiting** — Redis sliding-window rate limiter (100 req/min authenticated, 10 req/min unauthenticated)
- **Prompt Injection Filtering** — Two-layer detection (regex + LLM)
- **Request Routing** — Proxies requests to downstream microservices
- **SSE Streaming** — Proxies real-time research query streams from the Orchestrator
- **Audit Logging** — Append-only audit trail in PostgreSQL
- **Observability** — Structured JSON logging, OpenTelemetry tracing, Prometheus metrics

## Port

`8080`

## How to run locally

### Prerequisites
- Python 3.12+ (tested up to Python 3.14)
- PostgreSQL 16 running locally or via Docker
- Redis 7 running locally or via Docker

Note: If running natively without Docker, refer to the root [README.md](../README.md) for commands to set up native PostgreSQL, Redis, and schema tables.

### Install dependencies

```bash
cd gateway
pip install uv
uv venv .venv
source .venv/bin/activate   # On Windows: .venv\Scripts\activate
uv pip install -e ".[dev]"
```

### Configure environment

```bash
cp .env.example .env
# Fill in required values
```

### Run

```bash
uvicorn app.main:app --reload --port 8080
```

### Run with Docker

```bash
# From repo root:
docker-compose up gateway
```

## Run tests

```bash
cd gateway
pytest tests/ -v --cov=app
```

## Required Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | ✅ | Async PostgreSQL connection string |
| `REDIS_URL` | ✅ | Redis connection URL with password |
| `JWT_SECRET_KEY` | ✅ | Secret key for JWT signing (min 32 chars) |
| `JWT_ALGORITHM` | ✅ | JWT algorithm (default: HS256) |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | ✅ | Access token TTL in minutes |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | ✅ | Refresh token TTL in days |
| `ORCHESTRATOR_URL` | ✅ | URL of the Orchestrator service |
| `NEWS_MCP_URL` | ✅ | URL of the News MCP server |
| `RAG_SERVICE_URL` | ✅ | URL of the RAG service |
| `ANTHROPIC_API_KEY` | ⚠️ | Required for LLM-based injection detection |
| `OPENAI_API_KEY` | ⚠️ | Fallback LLM for injection detection |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | ❌ | OpenTelemetry collector endpoint |
