# FinAgent Pro — News MCP Server

This service wraps financial news APIs (Newsdata.io and NewsAPI.org) and exposes news search, general market news, and company earnings news.

## Getting Started

### Prerequisites
- Python >= 3.12 (specifically Python 3.14 for native development)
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
   uvicorn app.main:app --port 8091 --reload
   ```

## Running Tests
Run the pytest suite:
```bash
pytest tests/
```
