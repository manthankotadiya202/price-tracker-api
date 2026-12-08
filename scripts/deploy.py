"""Release step run by the hosting build (see [tool.vercel.scripts] in pyproject.toml).

Applies migrations, then loads demo data when SEED_ON_DEPLOY=true.
Uses DATABASE_URL_UNPOOLED when present, because migrations need a direct
connection rather than a pooled one.
"""

import os

from alembic import command
from alembic.config import Config


def main() -> None:
    direct_url = os.environ.get("DATABASE_URL_UNPOOLED")
    if direct_url:
        os.environ["DATABASE_URL"] = direct_url

    print("Applying migrations...")
    command.upgrade(Config("alembic.ini"), "head")

    if os.environ.get("SEED_ON_DEPLOY") == "true":
        from scripts import seed

        seed.main()


if __name__ == "__main__":
    main()
