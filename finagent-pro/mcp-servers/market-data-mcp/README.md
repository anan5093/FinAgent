# FinAgent Pro — Market Data MCP Server

This service provides real-time and historical stock price data, technical indicators, and sector performance metrics. It supports both Alpha Vantage and yfinance as data providers.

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
   uvicorn app.main:app --port 8090 --reload
   ```

## Running Tests
Run the pytest suite:
```bash
pytest tests/
```
