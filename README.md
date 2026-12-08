# Price Tracker API

A small REST API for tracking product prices over time. Record what an item costs, see its price history and statistics, and get a list of items that have dropped to your target price.

**Live API: [price-tracker-api-ashen.vercel.app/docs](https://price-tracker-api-ashen.vercel.app/docs)**. Try `GET /items`, `GET /alerts` or `GET /items/1/stats` in the interactive docs. Write requests need an API key.

**Python 3.13 · FastAPI · PostgreSQL · SQLAlchemy 2 · Alembic · Pytest · Docker · GitHub Actions**

## Features

- Items with an optional URL and **target price**
- Price history with timestamps, filterable by date
- Stats over a window: latest, lowest, highest, average, change in cents and percent
- **Alerts**: items whose latest price is at or below the target, biggest discount first
- API-key protection for writes, while reads stay public
- Interactive docs at `/docs` (Swagger UI) and `/redoc`

## Architecture

```mermaid
flowchart LR
    Client["Client<br/>(curl, scraper, UI)"] -->|JSON over HTTP| API
    subgraph API["FastAPI app"]
        Routes["Routes<br/>app/api"] --> Schemas["Pydantic schemas<br/>validation"]
        Routes --> Security["X-API-Key check<br/>(writes only)"]
        Routes --> Services["Services<br/>app/services"]
    end
    Services -->|SQLAlchemy 2| DB[("PostgreSQL")]
    Alembic["Alembic migrations"] --> DB
```

- **Routes** stay thin: they validate input, check access and map "not found" to 404.
- **Services** hold the queries and business rules. The alert and rounding rules are pure functions with their own unit tests.
- **Schemas** reject unknown fields, floats for money, and timestamps without a timezone.

```
app/
  api/          health, items, alerts routes
  services/     items (CRUD + latest price), stats (aggregates + alert rules)
  models.py     Item, PricePoint (SQLAlchemy 2 typed models)
  schemas.py    request and response models
  security.py   API key dependency
  config.py     settings from environment variables
migrations/     Alembic migrations
tests/          pytest suite (runs against real Postgres)
```

## Run it

### With Docker

```bash
docker compose up --build
docker compose exec api alembic upgrade head
docker compose exec api python -m scripts.seed   # optional demo data
```

The API is at http://localhost:8000 and the docs are at http://localhost:8000/docs. The compose file uses `API_KEY=local-dev-key` unless you set your own.

### Locally with uv

```bash
docker compose up -d db          # or use your own Postgres
cp .env.example .env             # then set API_KEY
uv sync
uv run alembic upgrade head
uv run python -m scripts.seed    # optional
uv run uvicorn app.main:app --reload
```

### On Vercel

The API is deployed on Vercel (which runs FastAPI as a serverless function) with a Neon Postgres database:

- Vercel finds `app.main:app` on its own.
- `[tool.vercel.scripts] build` runs `scripts/deploy.py` on every deploy: it applies Alembic migrations over the direct (unpooled) connection, then loads demo data if `SEED_ON_DEPLOY=true`.
- Plain `postgres://` URLs from the host are rewritten to use the psycopg 3 driver, and server-side prepared statements are off so the pooled connection works.

## Example

```bash
# Track an item (writes need the API key)
curl -X POST localhost:8000/items \
  -H "X-API-Key: $API_KEY" -H "content-type: application/json" \
  -d '{"name": "27-inch 4K monitor", "url": "https://shop.example.com/monitor-27", "target_price_cents": 32999}'

# Record a price
curl -X POST localhost:8000/items/1/prices \
  -H "X-API-Key: $API_KEY" -H "content-type: application/json" \
  -d '{"price_cents": 28265}'

# Stats for the last 30 days
curl localhost:8000/items/1/stats?days=30
```

```json
{
  "item_id": 1,
  "currency": "CAD",
  "days": 30,
  "count": 10,
  "latest_price_cents": 28265,
  "lowest_price_cents": 26817,
  "lowest_observed_at": "2026-11-29T17:09:48.816087Z",
  "highest_price_cents": 30402,
  "average_price_cents": 28613,
  "change_cents": -2137,
  "change_percent": -7.0,
  "target_price_cents": 32999,
  "below_target": true
}
```

## Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/health` | | App and database status (503 if the DB is unreachable) |
| GET | `/items` | | List items with their latest price (`limit`, `offset`, `q`) |
| POST | `/items` | key | Create an item |
| GET | `/items/{id}` | | One item with its latest price |
| PATCH | `/items/{id}` | key | Update the fields you send (`null` clears the target) |
| DELETE | `/items/{id}` | key | Delete an item and its prices |
| POST | `/items/{id}/prices` | key | Record a price (`observed_at` defaults to now) |
| GET | `/items/{id}/prices` | | Price history, newest first (`since`, `limit`) |
| GET | `/items/{id}/stats` | | Stats over the last `days` days (1–365, default 30) |
| GET | `/alerts` | | Items at or below their target price |

## Tests and quality checks

```bash
uv run pytest --cov      # 32 tests against a real Postgres test database, 99% coverage
uv run ruff check .      # lint
uv run ruff format .     # format
uv run mypy              # strict type checking
uv run alembic check     # fails if models and migrations have drifted
```

The test suite migrates the test database with Alembic, the same way production is migrated. Each test then runs inside a transaction that is rolled back, so tests are isolated and fast.

CI runs all of these on every pull request, plus a Docker image build.

## Decisions and trade-offs

- **Integer cents.** Prices are `int` cents in the database, the API and the calculations. The API rejects floats like `19.99`. Averages are rounded **half up** with `Decimal`, because Python's `round()` uses banker's rounding.
- **The database also enforces the rules.** Check constraints (positive prices, ISO currency codes) back up the Pydantic validation, and a naming convention keeps constraint names stable in migrations.
- **Latest price in one query.** A `row_number()` window function finds each item's latest price for list pages and alerts, with no N+1 queries. An index on `(item_id, observed_at DESC)` supports it.
- **API key, not user accounts.** That's enough for a single-owner service or a scraper posting prices. The key is compared in constant time, and writes are switched off if no key is set. With multiple users I'd move to OAuth2/JWT with per-user items.
- **Sync SQLAlchemy.** The workload is short database queries, so sync endpoints (run in FastAPI's thread pool) keep the code simple. Async would pay off if the service also fetched prices from other sites.

## What I'd add next

- A scheduled job that fetches prices from item URLs
- Email or webhook notifications when an alert fires
- Per-user accounts with OAuth2
- Price history charts in a small frontend
- Rate limiting and request IDs in logs

## License

MIT
