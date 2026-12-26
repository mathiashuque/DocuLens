"""Database errors are logged, so they must not carry document text."""

import pytest
from app.db.session import dispose_engine, get_engine
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


@pytest.mark.asyncio
async def test_failed_statement_error_omits_parameter_values(
    postgres_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    await dispose_engine()
    try:
        with pytest.raises(DBAPIError) as raised:
            async with get_engine().connect() as connection:
                await connection.execute(
                    text("INSERT INTO missing_table (body) VALUES (:body)"),
                    {"body": "private document text"},
                )
    finally:
        await dispose_engine()

    assert "private document text" not in str(raised.value)
