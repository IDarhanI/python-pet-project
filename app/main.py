
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database.db import Base, engine
from app.routers.requests import router as requests_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    print("Все таблицы созданы")

    yield

    await engine.dispose()


app = FastAPI(
    title="Мой старт",
    lifespan=lifespan,
)

app.include_router(requests_router)
