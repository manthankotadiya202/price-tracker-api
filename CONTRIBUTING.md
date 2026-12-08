# Working on this project

## Rules

- **Small pull requests.** One feature or fix per branch.
- **Tests first for business rules.** Prices, statistics and alert rules get a failing test before the code.
- **Money is integer cents.** Prices are stored and calculated as `int` cents and only shown as decimals in API responses that ask for it.
- **No secrets in code.** Settings come from environment variables (`app/config.py`). `.env` is git-ignored; `.env.example` lists every variable.
- **Schema changes go through Alembic.** Change the models, run `uv run alembic revision --autogenerate -m "..."`, review the file, commit it.
- **CI must be green:** Ruff, mypy (strict), pytest with at least 90% coverage, and the Docker build.

## Local checks

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest --cov
```
