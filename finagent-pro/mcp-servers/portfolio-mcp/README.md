# FinAgent Pro — Portfolio MCP Server

This service manages portfolio holdings and calculates historical valuation performance by calling the Market Data MCP.

## Getting Started

### Prerequisites
- Python >= 3.12 (specifically Python 3.14 for native development)
- Running PostgreSQL database (initialized with Phase 1 schema)
- Running Redis instance

### Installation
1. Install dependencies:
   ```bash
   pip install -e .
   ```

2. Copy and configure the environment variables:
   ```bash
   cp .env.example .env
   ```

3. Run the service:
   ```bash
   uvicorn app.main:app --port 8093 --reload
   ```

## Running Tests
Run the pytest suite:
```bash
pytest tests/
```
