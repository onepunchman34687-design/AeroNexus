"""Production WSGI entrypoint for gunicorn (see render.yaml).

Local:   gunicorn --bind 127.0.0.1:5000 wsgi:app
Render:  gunicorn wsgi:app --bind 0.0.0.0:$PORT --preload

--preload imports this module (and therefore the one-time database bootstrap)
in a single master process before the workers fork, so a fresh deploy cannot
seed the same empty database from several workers at once.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app  # noqa: E402
from app.bootstrap import bootstrap  # noqa: E402

app = create_app()

# Create + seed + verify the demo dataset when the database is missing/empty.
bootstrap(app)

# gunicorn looks for `app`.
__all__ = ["app"]
