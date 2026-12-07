"""Local 'production-like' runner: python serve.py (Waitress, no debug server).

On Render the gunicorn command from render.yaml is used instead; this file is a
no-Docker way to run the app the way it behaves in production.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from waitress import serve  # noqa: E402

from app import create_app  # noqa: E402
from app.bootstrap import bootstrap  # noqa: E402
from config import Config  # noqa: E402

app = create_app()

if __name__ == "__main__":
    bootstrap(app)

    threads = 4
    print(
        f"AeroNexus API (Waitress) on http://{Config.HOST}:{Config.PORT} "
        f"env={Config.ENVIRONMENT} threads={threads}"
    )
    serve(app, host=Config.HOST, port=Config.PORT, threads=threads)
