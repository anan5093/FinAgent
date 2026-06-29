# FinAgent Pro — Finance MCP Server

This service wraps the yfinance library and provides fundamental financials (income statement, balance sheet, cash flow), key financial ratios, and general company profile information.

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
   uvicorn app.main:app --port 8092 --reload
   ```

## Running Tests
Run the pytest suite:
```bash
pytest tests/
```
