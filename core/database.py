from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.ext.asyncio import AsyncSession


class DatabaseUnavailableError(RuntimeError):
    pass


def database_connection_error_message(url: URL) -> str:
    host = url.host or "non défini"
    port = url.port or 5432
    return (
        f"Connexion à PostgreSQL impossible sur {host}:{port}. "
        "Vérifiez que PostgreSQL est démarré et accessible, et que DATABASE_URL utilise "
        "son vrai nom d'hôte. En hébergement par conteneurs, localhost désigne le conteneur du bot."
    )


def create_database_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def check_database(engine: AsyncEngine) -> None:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except (OSError, SQLAlchemyError) as exc:
        raise DatabaseUnavailableError(database_connection_error_message(engine.url)) from exc
