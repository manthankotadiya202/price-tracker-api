# Price Tracker API

A small FastAPI + PostgreSQL service for tracking product prices over time.

Work in progress. Full documentation is coming as features land.

```bash
docker compose up -d db
uv sync
uv run uvicorn app.main:app --reload
```
