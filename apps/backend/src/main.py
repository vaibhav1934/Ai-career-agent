import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from core.config import get_settings
from core.database import (
    create_database_engine,
    dispose_database_engine,
    session_factory,
)
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

settings = get_settings()
engine = create_database_engine(settings)
sessions = session_factory(engine)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    dispose_database_engine(engine)


app = FastAPI(
    title="AI Career Agent API",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)


@app.get("/health/live")
def health_live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
async def health_ready() -> JSONResponse:
    def check_database() -> None:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")

    try:
        loop = asyncio.get_running_loop()
        check = loop.run_in_executor(None, check_database)
        await asyncio.wait_for(asyncio.shield(check), timeout=3.0)
        return JSONResponse(status_code=200, content={"status": "ok"})
    except (SQLAlchemyError, TimeoutError):
        return JSONResponse(status_code=503, content={"status": "unavailable"})
