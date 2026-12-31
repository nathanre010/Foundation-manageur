"""Prépare l'environnement local, applique les migrations et démarre le bot."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIREMENTS = ROOT / "requirements.txt"
VENV = ROOT / ".venv"
ENV_FILE = ROOT / ".env"
ENV_TEMPLATE = ROOT / ".env.example"
DEPENDENCY_MARKER = VENV / ".requirements.sha256"
DATABASE_CHECK = """
import asyncio
import sys

from config.settings import get_settings
from core.database import DatabaseUnavailableError, check_database, create_database_engine

async def check():
    engine = create_database_engine(get_settings().database_url.get_secret_value())
    try:
        await check_database(engine)
    finally:
        await engine.dispose()

try:
    asyncio.run(check())
except DatabaseUnavailableError as exc:
    print(exc, file=sys.stderr)
    raise SystemExit(1)
"""


def venv_python() -> Path:
    if os.name == "nt":
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def ensure_env_file(env_file: Path = ENV_FILE, template: Path = ENV_TEMPLATE) -> bool:
    if env_file.exists():
        return False
    shutil.copyfile(template, env_file)
    return True


def prepare_environment() -> Path:
    if sys.version_info < (3, 12):
        raise RuntimeError("Python 3.12 ou supérieur est requis.")
    if ensure_env_file():
        print("Fichier .env créé depuis .env.example : renseignez le token et le mot de passe PostgreSQL.")

    python = venv_python()
    if not python.exists():
        print("Création de l'environnement virtuel .venv...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], cwd=ROOT, check=True)

    digest = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    if not DEPENDENCY_MARKER.exists() or DEPENDENCY_MARKER.read_text(encoding="utf-8").strip() != digest:
        print("Installation des dépendances...")
        subprocess.run(
            [str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
            cwd=ROOT,
            check=True,
        )
        DEPENDENCY_MARKER.write_text(digest, encoding="utf-8")
    return python


def main() -> int:
    try:
        python = prepare_environment()
        subprocess.run(
            [
                str(python),
                "-c",
                (
                    "from config.settings import get_settings; "
                    "s=get_settings(); "
                    "t=s.discord_token.get_secret_value() if s.discord_token else ''; "
                    "assert t.strip() and not t.startswith('COLLER_'), "
                    "'Remplacez DISCORD_TOKEN dans .env'; "
                    "assert 'CHOISIR_UN_MOT_DE_PASSE' not in s.database_url.get_secret_value(), "
                    "'Remplacez le mot de passe PostgreSQL dans .env'"
                ),
            ],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [str(python), "-c", DATABASE_CHECK],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [str(python), "-m", "alembic", "upgrade", "head"],
            cwd=ROOT,
            check=True,
        )
        print("Démarrage de Foundation Manager + Protect...")
        return subprocess.run([str(python), str(ROOT / "main.py")], cwd=ROOT).returncode
    except subprocess.CalledProcessError as exc:
        print(f"Le démarrage a échoué (code {exc.returncode}). Vérifiez .env et PostgreSQL.", file=sys.stderr)
        return exc.returncode or 1
    except (OSError, RuntimeError) as exc:
        print(f"Impossible de démarrer le bot : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
