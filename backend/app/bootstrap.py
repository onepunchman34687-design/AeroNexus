"""Create, seed and verify the demo database on first boot.

The SQLite file lives on the host's ephemeral disk, so a fresh deploy starts
with an empty directory. This module makes the app self-provisioning: create
the schema, load the 2025-08-15 demo dataset and verify it, with no manual
`python seed.py` step.
"""

import logging

from sqlalchemy import inspect

from app.models import Flight, db

logger = logging.getLogger(__name__)

# Tables that must exist before the schema counts as ready.
REQUIRED_TABLES = ("airports", "flights", "gates")


def schema_is_ready() -> bool:
    """True when the core tables exist (must run inside an app context)."""
    tables = set(inspect(db.engine).get_table_names())
    return all(table in tables for table in REQUIRED_TABLES)


def is_seeded() -> bool:
    return schema_is_ready() and Flight.query.count() > 0


def seed_if_empty(app) -> bool:
    """Create + seed + verify. Returns True when seeding actually ran."""
    with app.app_context():
        db.create_all()

        if is_seeded():
            logger.info(
                "Database ready: %s flights already present.", Flight.query.count()
            )
            return False

        logger.info("Empty database detected - seeding the demo dataset...")
        from seed import seed  # lazy: seed.py imports the app factory

        # seed() drops + recreates all tables, loads the dataset, prints a count
        # summary and runs verify_seed_data() (raises if inconsistent).
        seed(app)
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
