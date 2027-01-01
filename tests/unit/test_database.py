import asyncio

from sqlalchemy.engine import make_url

from core.database import (
    check_database,
    create_database_engine,
    database_connection_error_message,
)


def test_database_error_explains_container_localhost_without_leaking_credentials() -> None:
    url = make_url("postgresql+asyncpg://db_user:private-password@localhost:5432/foundation")

    message = database_connection_error_message(url)

    assert "localhost:5432" in message
    assert "localhost désigne le conteneur du bot" in message
    assert "private-password" not in message


def test_sqlite_connection_error_mentions_file_permissions() -> None:
    url = make_url("sqlite+aiosqlite:////tmp/foundation.db")

    message = database_connection_error_message(url)

    assert "/tmp/foundation.db" in message
    assert "permission d'écriture" in message


def test_sqlite_connection_enables_foreign_key_checks() -> None:
    async def verify() -> None:
        engine = create_database_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.connect() as connection:
                enabled = await connection.exec_driver_sql("PRAGMA foreign_keys")
                assert enabled.scalar_one() == 1
                await check_database(engine)
        finally:
            await engine.dispose()

    asyncio.run(verify())
