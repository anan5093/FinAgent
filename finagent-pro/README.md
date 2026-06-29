# FinAgent Pro

Enterprise Agentic Financial Intelligence Platform

## Architecture

FinAgent Pro is a modular, service-per-business-domain platform. Each service is independently runnable and deployable. No shared local packages — all inter-service communication is via HTTP APIs or Redis Streams.

```
finagent-pro/
├── docker-compose.yml
├── .env.example
├── gateway/           ← API Gateway (FastAPI, port 8080)
├── orchestrator/      ← Research Orchestrator (FastAPI, port 8081)
├── agents/            ← Specialized AI agent workers
├── mcp-servers/       ← MCP data servers
├── rag-service/       ← Document ingestion & retrieval
├── frontend/          ← Next.js UI
├── infra/             ← Kubernetes, Terraform, Helm
└── observability/     ← Prometheus, Grafana, OTel
```

## Quick Start

### Prerequisites
- Docker 24+ and Docker Compose v2
- Python 3.12+ (for local development)
- Node.js 20+ (for frontend)

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env and fill in all required API keys
nano .env
```

### 2. Start infrastructure (Choose Option A or B)

#### Option A: With Docker (Recommended)
```bash
docker-compose up -d postgres redis chromadb
# Wait for health checks to pass
docker-compose ps
```

#### Option B: Without Docker (WSL / Native Ubuntu Development)
If you do not have Docker, you can run PostgreSQL, Redis, and ChromaDB services natively:

##### 1. Install and Start PostgreSQL & Redis
```bash
sudo apt update
sudo apt install -y postgresql postgresql-contrib redis-server

# Start the services
sudo service postgresql start
sudo service redis-server start
```

##### 2. Configure PostgreSQL User and Schema
Configure the `finagent` user and load the database schema:
```bash
# Create user and database
sudo -u postgres psql -c "CREATE USER finagent WITH PASSWORD 'changeme_strong_password';"
sudo -u postgres psql -c "CREATE DATABASE finagent OWNER finagent;"

# Load schema
psql -h localhost -U finagent -d finagent -f infra/postgres/init.sql
```

##### 3. Start ChromaDB Locally
Install `chromadb` in a global/user environment and start the dev server:
```bash
pip install chromadb
chroma run --path ./chroma_data --port 8000
```

### 3. Start all services

#### Option A (Docker):
```bash
docker-compose up -d
```

#### Option B (Manual local development):
Run each service individually using their respective virtual environments (see service directories, e.g. `gateway/README.md`).

### 4. Verify
```bash
curl http://localhost:8080/health
```

## Services

| Service | Port | Description |
|---------|------|-------------|
| API Gateway | 8080 | Single entry point for all client requests |
| Orchestrator | 8081 | Multi-agent research coordinator |
| Market Data MCP | 8090 | Real-time and historical market data |
| News MCP | 8091 | Financial news aggregation |
| Finance MCP | 8092 | Fundamental financial data |
| Portfolio MCP | 8093 | Portfolio analytics |
| RAG Service | 8094 | Document ingestion and retrieval |
| PostgreSQL | 5432 | Primary relational database |
| Redis | 6379 | Cache and message queue |
| ChromaDB | 8000 | Vector database for RAG |

## Environment Variables

See `.env.example` for the complete list of required environment variables with descriptions.

Key external dependencies requiring API keys:
- **Anthropic** — Claude LLM (`ANTHROPIC_API_KEY`)
- **OpenAI** — Embeddings and fallback LLM (`OPENAI_API_KEY`)
- **Market Data Provider** — Price data (`MARKET_DATA_API_KEY`)
- **News Provider** — Financial news (`NEWS_API_KEY`)

## Development

Each service has its own `README.md` with service-specific run instructions.

## License

Proprietary — All rights reserved.
