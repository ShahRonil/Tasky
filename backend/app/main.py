import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, engine
from app.routers import daily_brief, nudges, tasks
from app.routers import websocket as ws_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database ready: %s", settings.database_url.split("://")[0])
    except Exception as exc:
        logger.error(
            "Database connection failed (%s). "
            "For local dev, use SQLite: DATABASE_URL=sqlite+aiosqlite:///./tasky.db",
            exc,
        )
        raise
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    description="Tasky — AI-powered proactive productivity on GCP",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks.router)
app.include_router(daily_brief.router)
app.include_router(nudges.router)
app.include_router(ws_router.router)


@app.get("/")
async def root():
    return {
        "service": settings.app_name,
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "api": {
            "tasks": "POST /api/tasks",
            "daily_brief": "POST /api/daily-brief",
            "nudges": "POST /api/nudges/execute",
            "live_audio": "WS /ws/live",
        },
    }


@app.get("/health")
async def health():
    return {"status": "ok", "service": settings.app_name}
