import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from alembic.config import Config
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from alembic import command
from app.api import auth, books, reading
from app.db.seed import seed
from app.db.session import engine
from app.services.external import cache

ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(command.upgrade, Config(str(ROOT / "alembic.ini")), "head")
    if os.getenv("SEED", "1") == "1":
        await seed()
    yield
    if cache:
        await cache.aclose()
    await engine.dispose()


app = FastAPI(title="elibrary • Электронная библиотека", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    # Не возвращаем введённые пароли и полный текст книги в сообщении об ошибке.
    fields = [str(item["loc"][-1]) for item in error.errors() if item["loc"]]
    if fields == ["body"] and error.errors()[0]["type"] == "value_error":
        return JSONResponse(
            status_code=422, content={"detail": "Проверьте годы рождения и издания"}
        )
    return JSONResponse(
        status_code=422, content={"detail": "Проверьте поля: " + ", ".join(fields)}
    )


for router in (auth.router, books.router, reading.router):
    app.include_router(router, prefix="/api")

dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
