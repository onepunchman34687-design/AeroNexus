"""Start the AeroNexus API locally: python run.py -> http://localhost:5000

Honours PORT (set by hosting platforms) and AERONEXUS_PORT. The database is
created and seeded automatically when it is missing or empty.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app  # noqa: E402
from app.bootstrap import bootstrap  # noqa: E402
from config import Config  # noqa: E402

app = create_app()

if __name__ == "__main__":
    debug = os.getenv("FLASK_ENV", "development") == "development"

    bootstrap(app)

    print(
        f"AeroNexus API starting on http://{Config.HOST}:{Config.PORT}  "
        f"(debug={debug})"
    )
    # use_reloader keeps one process, which makes the server easy to stop.
    app.run(host=Config.HOST, port=Config.PORT, debug=debug, use_reloader=False)
