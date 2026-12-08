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


def _flag(name: str, default: str = "true") -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


def _port(default: int = 5000) -> int:
    """Explicit local override wins over a platform-injected PORT.

    A stray PORT variable inherited from other tooling must not silently move
    the local API, so AERONEXUS_PORT is checked first; on Render (which sets
    PORT and no AERONEXUS_PORT) the platform value is used.
    """
    for name in ("AERONEXUS_PORT", "PORT"):
        raw = (os.getenv(name) or "").strip()
        if raw.isdigit() and int(raw) > 0:
            return int(raw)
    return default


# Managed Postgres providers hand out `postgres://` or `postgresql://` URLs.
# SQLAlchemy 2 needs the driver spelled out, and the driver this project ships
# is psycopg 3, so both forms map onto `postgresql+psycopg://`.
POSTGRES_PREFIXES = (
    ("postgres://", "postgresql+psycopg://"),
    ("postgresql://", "postgresql+psycopg://"),
)


def resolve_database_uri(uri: str) -> str:
    """Normalise DATABASE_URL into a URI SQLAlchemy can use.

    * `postgres://`/`postgresql://` become `postgresql+psycopg://`.
    * A relative SQLite path is made absolute against backend/, because
      `sqlite:///aeronexus.db` is otherwise relative to the current working
      directory, which would give seed.py and run.py two different databases.
    """
    uri = (uri or "").strip() or "sqlite:///aeronexus.db"

    for prefix, replacement in POSTGRES_PREFIXES:
        if uri.startswith(prefix):
            return f"{replacement}{uri[len(prefix):]}"

    prefix = "sqlite:///"
    if uri.startswith(prefix) and ":memory:" not in uri:
        path = uri[len(prefix):]
        if not os.path.isabs(path):
            return f"{prefix}{(BASE_DIR / path).as_posix()}"
    return uri


class Config:
    # development | demo | production
    # "demo" keeps the public demo's write endpoints open. "production"
    # requires an X-Admin-Token header on every write endpoint (app/auth.py).
    ENVIRONMENT = (
        os.getenv("ENVIRONMENT") or os.getenv("FLASK_ENV") or "development"
    ).strip().lower()

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = resolve_database_uri(
        os.getenv("DATABASE_URL", "sqlite:///aeronexus.db")
    )
    IS_POSTGRES = SQLALCHEMY_DATABASE_URI.startswith("postgresql")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        # Managed Postgres drops idle connections; recycle before it does.
        **(
            {"pool_recycle": 300, "pool_size": 5, "max_overflow": 10}
            if IS_POSTGRES
            else {}
        ),
    }

    # Create + seed + verify the demo dataset on first boot when the database
    # is empty (Render's disk is ephemeral, so this runs after every redeploy).
    AUTO_SEED = _flag("AUTO_SEED", "true")

    RESET_ALLOWED = _flag("RESET_ALLOWED", "true")
    ADMIN_TOKEN = (os.getenv("ADMIN_TOKEN") or "").strip()

    # V2 cascade engine limits (clamped in the service, never trusted raw).
    CASCADE_MAX_DEPTH = int(os.getenv("CASCADE_MAX_DEPTH", "3"))
    CASCADE_MAX_NODES = int(os.getenv("CASCADE_MAX_NODES", "200"))

    # Browser origins allowed to call this API: the Vite dev server (5173), the
    # Vite preview server (4173) and, in deployment, the Vercel origin(s).
    # Trailing slashes are stripped because browsers never send one.
    CORS_ORIGINS = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:4173,http://127.0.0.1:4173",
        ).split(",")
        if origin.strip()
    ]

    # Platforms (Render, Railway, Fly, ...) inject PORT and route to it;
    # AERONEXUS_PORT is the explicit local override and wins when both are set.
    PORT = _port()
    HOST = os.getenv("AERONEXUS_HOST") or (
        "0.0.0.0" if ENVIRONMENT == "production" else "127.0.0.1"
    )
