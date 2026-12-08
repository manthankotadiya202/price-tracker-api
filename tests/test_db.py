from sqlalchemy import text

from app.db import get_db


def test_get_db_yields_a_working_session_and_closes_it() -> None:
    generator = get_db()
    session = next(generator)
    assert session.execute(text("SELECT 1")).scalar_one() == 1
    generator.close()
