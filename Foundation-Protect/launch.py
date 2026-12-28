"""Lanceur multiplateforme : prépare l'environnement puis démarre le bot."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
REQUIREMENTS = PROJECT_ROOT / "requirements.txt"
VENV_DIR = PROJECT_ROOT / ".venv"
DEPENDENCY_MARKER = VENV_DIR / ".requirements.sha256"


def virtualenv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def requirements_digest() -> str:
    return hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()


def prepare_environment() -> Path:
    if sys.version_info < (3, 12):
        raise RuntimeError("Python 3.12 ou supérieur est requis pour Foundation Protect.")

    python = virtualenv_python()
    if not python.exists():
        print("Création de l'environnement Python Foundation Protect (.venv)...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)

    digest = requirements_digest()
    if not DEPENDENCY_MARKER.exists() or DEPENDENCY_MARKER.read_text(encoding="utf-8").strip() != digest:
        print("Installation des dépendances Foundation Protect...")
        subprocess.run(
            [str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
            cwd=PROJECT_ROOT,
            check=True,
        )
        DEPENDENCY_MARKER.write_text(digest, encoding="utf-8")
    return python


def main() -> int:
    try:
        python = prepare_environment()
        subprocess.run(
            [str(python), "-m", "alembic", "upgrade", "head"],
            cwd=PROJECT_ROOT,
            check=True,
        )
        print("Démarrage de Foundation Protect...")
        return subprocess.run([str(python), str(PROJECT_ROOT / "main.py")], cwd=PROJECT_ROOT).returncode
    except subprocess.CalledProcessError as exc:
        print(f"Échec d'une commande du lanceur (code {exc.returncode}).", file=sys.stderr)
        return exc.returncode or 1
    except (OSError, RuntimeError) as exc:
        print(f"Impossible de démarrer Foundation Protect : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
