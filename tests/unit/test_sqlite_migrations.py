import asyncio
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from models import AuditLog, Department

ROOT = Path(__file__).resolve().parents[2]


def test_sqlite_migrations_and_orm_persistence(tmp_path: Path) -> None:
    database_path = tmp_path / "foundation.db"
    database_url = URL.create("sqlite+aiosqlite", database=str(database_path)).render_as_string()
    environment = os.environ.copy()
    environment["DATABASE_URL"] = database_url

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    with sqlite3.connect(database_path) as connection:
        seeded = connection.execute("SELECT COUNT(*) FROM departments").fetchone()
        assert seeded == (10,)
        pending_index = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'index' "
            "AND name = 'uq_pending_recruitment_discord_department'"
        ).fetchone()
        assert pending_index is not None
        assert "WHERE status = 'pending'" in pending_index[0]

    async def verify_orm() -> None:
        engine = create_async_engine(database_url)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory.begin() as session:
                department = await session.get(Department, "SEC")
                assert department is not None
                session.add(AuditLog(action="sqlite_test", details={"database": "sqlite"}))
            async with session_factory() as session:
                audit = await session.scalar(select(AuditLog).where(AuditLog.action == "sqlite_test"))
                assert audit is not None
                assert audit.details == {"database": "sqlite"}
        finally:
            await engine.dispose()

    asyncio.run(verify_orm())
