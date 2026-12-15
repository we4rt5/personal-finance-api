import logging
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.operations import router as operations_router
from app.api.v1.rates import router as rates_router
from app.api.v1.users import router as users_router
from app.api.v1.wallets import router as wallet_router
from app.database import engine
from app.dependency import get_db


@asynccontextmanager
async def lifespan(app):
    async with engine.connect() as connection:
        revision = await connection.scalar(
            text("SELECT version_num FROM alembic_version")
        )
        if revision != "002":
            raise RuntimeError("Run alembic upgrade head before starting")
    yield
    await engine.dispose()


app = FastAPI(title="Personal Finance API", version="0.1.0", lifespan=lifespan)
app.mount(
    "/static",
    StaticFiles(directory=Path(__file__).parent / "app/static"),
    name="static",
)

app.include_router(wallet_router, prefix="/api/v1", tags=["wallet"])
app.include_router(operations_router, prefix="/api/v1", tags=["operations"])
app.include_router(users_router, prefix="/api/v1", tags=["users"])

app.include_router(rates_router, prefix="/api/v1", tags=["rates"])


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(Path(__file__).parent / "app/static/index.html")


@app.middleware("http")
async def request_context(request, call_next):
    request_id = uuid4().hex
    try:
        response = await call_next(request)
    except Exception:
        logging.getLogger("app").exception("Unhandled error request_id=%s", request_id)
        response = JSONResponse(
            status_code=500, content={"detail": "Internal server error"}
        )
    response.headers["X-Request-ID"] = request_id
    return response


@app.get("/health/live", tags=["health"])
async def live():
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
async def ready(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return {"status": "ok"}
