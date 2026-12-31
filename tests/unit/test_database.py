from sqlalchemy.engine import make_url

from core.database import database_connection_error_message


def test_database_error_explains_container_localhost_without_leaking_credentials() -> None:
    url = make_url("postgresql+asyncpg://db_user:private-password@localhost:5432/foundation")

    message = database_connection_error_message(url)

    assert "localhost:5432" in message
    assert "localhost désigne le conteneur du bot" in message
    assert "private-password" not in message
