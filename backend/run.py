"""Start the AeroNexus API: python run.py -> http://localhost:5000"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app  # noqa: E402
from config import Config  # noqa: E402

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("AERONEXUS_PORT", str(Config.PORT)))
    debug = os.getenv("FLASK_ENV", "development") == "development"

    with app.app_context():
        from app.models import db

        db.create_all()

    print(f"AeroNexus API starting on http://localhost:{port}  (debug={debug})")
    # use_reloader keeps one process, which makes the server easy to stop.
    app.run(host="127.0.0.1", port=port, debug=debug, use_reloader=False)
