"""AeroNexus backend configuration.

All values come from environment variables (see .env.example) with safe
development defaults so the app runs even with no .env file at all.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load backend/.env into the process environment (no-op if the file is absent).
load_dotenv(BASE_DIR / ".env")


def resolve_database_uri(uri: str) -> str:
    """Make relative SQLite paths point at backend/, not Flask's instance/ dir.

    `sqlite:///aeronexus.db` is relative to the current working directory by
    default, which would give seed.py and run.py two different databases
    depending on where they were started from.
    """
    prefix = "sqlite:///"
    if uri.startswith(prefix) and ":memory:" not in uri:
        path = uri[len(prefix):]
        if not os.path.isabs(path):
            return f"{prefix}{(BASE_DIR / path).as_posix()}"
    return uri


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = resolve_database_uri(
        os.getenv("DATABASE_URL", "sqlite:///aeronexus.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    RESET_ALLOWED = os.getenv("RESET_ALLOWED", "true").strip().lower() == "true"

    # V2 cascade engine limits (clamped in the service, never trusted raw).
    CASCADE_MAX_DEPTH = int(os.getenv("CASCADE_MAX_DEPTH", "3"))
    CASCADE_MAX_NODES = int(os.getenv("CASCADE_MAX_NODES", "200"))

    # Vite dev server origins only. Never relax this to "*".
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    # Deliberately not plain PORT: generic PORT variables inherited from other
    # tools would silently move the API off 5000 and break CORS/README steps.
    PORT = int(os.getenv("AERONEXUS_PORT", "5000"))
