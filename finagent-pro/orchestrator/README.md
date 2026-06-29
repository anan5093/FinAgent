# FinAgent Pro — Research Orchestrator

This service is the brain of the FinAgent Pro platform. It classifies user queries, decomposes them into parallel worker tasks, publishes tasks to Redis Streams, aggregates the results, and synthesizes final investment research reports.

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
   uvicorn app.main:app --port 8081 --reload
   ```

## Running Tests
Run the pytest suite:
```bash
pytest tests/
```
