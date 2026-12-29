"""app/main.py – FastAPI entry point."""
import sys
import io

# Force UTF-8 encoding on standard output/error to prevent Windows cp1252 print crashes
if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "buffer"):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.api import auth, query, training, share

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("cortexaai")
settings = get_settings()

app = FastAPI(
    title="Vanna AI – Multi-DB NL Query API",
    version="1.0.0",
    description="Natural language to SQL with role-based access, context memory, and feedback-driven training.",
)

@app.on_event("startup")
def on_startup():
    from app.db.auth_db import init_db
    logger.info("=" * 55)
    logger.info("  Vanna AI – Backend Starting Up")
    logger.info("=" * 55)
    logger.info(f"  CORS allowed origins: {_CORS_ORIGINS}")
    logger.info("-" * 55)
    logger.info("  Connecting to PostgreSQL auth database...")
    try:
        ok = init_db()
        if ok:
            logger.info("  ✅ PostgreSQL auth DB connected and initialized OK")
        else:
            logger.error("  ❌ PostgreSQL auth DB FAILED to initialize (check POSTGRES_CONNECTION_STRING / password)")
    except Exception as e:
        logger.error(f"  ❌ PostgreSQL auth DB FAILED to initialize: {e}")
    logger.info("=" * 55)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Covers all ports Vite may choose (5173-5176) on localhost and network IP,
# plus any HTTPS/custom origins configured in .env FRONTEND_ORIGINS.
_CORS_ORIGINS = list(dict.fromkeys([
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:5175",
    "http://localhost:5176",
    "http://192.168.11.232:5173",
    "http://192.168.11.232:5174",
    "http://192.168.11.232:5175",
    "http://192.168.11.232:5176",
    *settings.frontend_origins,
]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["WWW-Authenticate"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(query.router)
app.include_router(training.router)
app.include_router(share.router)


@app.get("/")
async def root():
    return {"message": "Vanna AI API is running", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "ok"}