"""Bring the database to the current schema and seed the demo dataset.

The demo database is provisioned from Alembic, not from ``db.create_all()``: a
fresh (empty) SQLite file or managed Postgres database is upgraded to the latest
revision and then seeded. That leaves ``alembic_version`` at the head revision,
so a first boot needs no manual ``flask db stamp head`` step and later
``flask db migrate``/``flask db upgrade`` work immediately.
"""

import logging
from pathlib import Path

from sqlalchemy import inspect

from app.models import Flight, db

logger = logging.getLogger(__name__)

# Resolved from this file so it works whatever the process' working directory
# is (gunicorn on Render starts in backend/, tests may not).
MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"

# Tables that must exist before the schema counts as ready.
REQUIRED_TABLES = ("airports", "flights", "gates")


def schema_is_ready() -> bool:
    """True when the core tables exist (must run inside an app context)."""
    tables = set(inspect(db.engine).get_table_names())
    return all(table in tables for table in REQUIRED_TABLES)


def is_seeded() -> bool:
    return schema_is_ready() and Flight.query.count() > 0


def upgrade_schema(revision: str = "head") -> None:
    """Apply every Alembic revision, creating the schema on an empty database."""
    from flask_migrate import upgrade

    logger.info("Applying Alembic migrations up to %s...", revision)
    upgrade(directory=str(MIGRATIONS_DIR), revision=revision)


def seed_if_empty(app) -> bool:
    """Create the schema, seed and verify. Returns True when seeding ran."""
    with app.app_context():
        if not schema_is_ready():
            # First boot: migrations own the schema (and record themselves in
            # alembic_version), so no db.create_all() and no manual stamping.
            upgrade_schema()

        if is_seeded():
            logger.info(
                "Database ready: %s flights already present.", Flight.query.count()
            )
            return False

        logger.info("Empty database detected - seeding the demo dataset...")
        from seed import seed  # lazy: seed.py imports the app factory

        # schema is already at head; seed() only loads and verifies the rows.
        seed(app, recreate_schema=False)
        logger.info(
            "Demo dataset seeded and verified: %s flights.", Flight.query.count()
        )
        return True


def bootstrap(app) -> bool:
    """First-boot hook used by wsgi.py, run.py and serve.py."""
    if not app.config.get("AUTO_SEED", True):
        logger.info("AUTO_SEED is disabled - skipping the database bootstrap.")
        return False
    return seed_if_empty(app)
