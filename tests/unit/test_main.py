import asyncio
import sqlite3
import subprocess
import sys
from pathlib import Path

from config.settings import get_settings
from main import main


def test_main_migrates_sqlite_before_starting_bot(monkeypatch, tmp_path: Path) -> None:
    database_path = tmp_path / "startup.db"
    monkeypatch.setenv("DISCORD_TOKEN", "test-token")
    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    get_settings.cache_clear()
    real_subprocess_run = subprocess.run

    def migrate(command, *, cwd, check) -> None:
        assert command[1:] == ["-m", "alembic", "upgrade", "head"]
        real_subprocess_run(
            [
                sys.executable,
                "-m",
                "alembic",
                "-x",
                f"database_url=sqlite+aiosqlite:///{database_path}",
                "upgrade",
                "head",
            ],
            cwd=cwd,
            check=check,
        )

    def fake_run(self, token: str, **kwargs) -> None:
        assert token == "test-token"
        with sqlite3.connect(database_path) as connection:
            version = connection.execute("SELECT version_num FROM alembic_version").fetchone()
            department_count = connection.execute("SELECT COUNT(*) FROM departments").fetchone()
        assert version == ("0008",)
        assert department_count == (10,)
        asyncio.run(self.close())

    monkeypatch.setattr("main.subprocess.run", migrate)
    monkeypatch.setattr("main.FoundationBot.run", fake_run)
    try:
        assert main() == 0
    finally:
        get_settings.cache_clear()
