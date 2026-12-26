"""Settings, read once from environment variables."""

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
IS_PRODUCTION = ENVIRONMENT == "production"

DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{BACKEND_DIR / 'foolscap.db'}"
# Hosting providers hand out postgres:// or postgresql:// URLs. SQLAlchemy needs
# the driver named explicitly to use psycopg 3.
for prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(prefix):]
        break

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    if IS_PRODUCTION:
        raise RuntimeError("SECRET_KEY must be set when ENVIRONMENT=production")
    SECRET_KEY = "local-development-only"

# Seeds the demo accounts and shows them on the sign-in page.
DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"

SESSION_COOKIE = "foolscap_session"
SESSION_MAX_AGE_SECONDS = 7 * 24 * 60 * 60

MAX_TITLE_LENGTH = 200
MAX_CONTENT_BYTES = 1_000_000
MAX_UPLOAD_BYTES = 2_000_000

FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST") or BACKEND_DIR.parent / "frontend" / "dist")
