import os

from unittest.mock import AsyncMock
from app.services import gemini
# этот импорт добавь в начало conftest.py — нужен, чтобы подменить функцию
from app.routers import requests as requests_router_module

# До импорта приложения: чтобы конфиг не требовал реальный .env в тестах.
os.environ.setdefault("GEMINI_API_KEY", "test-api-key")

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import db as db_module
from app.database.base import Base
from app.main import app


@pytest_asyncio.fixture
async def test_db(tmp_path, monkeypatch):
    """Подменяет БД приложения на временный SQLite-файл.

    Каждый тест получает чистую базу: tmp_path — уникальная
    временная папка, которую pytest удаляет после прогона.
    """
    db_file = tmp_path / "test.db"
    engine = create_async_engine(url=f"sqlite+aiosqlite:///{db_file}")
    test_session = async_sessionmaker(bind=engine, expire_on_commit=False)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    monkeypatch.setattr(db_module, "async_session", test_session)

    yield

    await engine.dispose()


@pytest_asyncio.fixture
async def client(test_db):
    """HTTP-клиент, который вызывает приложение напрямую в памяти.

    Зависит от test_db — значит, все запросы в тесте идут
    в тестовую базу, а не в реальный requests.db.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as async_client:
        yield async_client


@pytest.fixture
def mock_gemini(monkeypatch):
    """Подменяет вызов Gemini фейковым ответом.

    Тесты не должны ходить в реальный API Google: это медленно,
    платно и делает тесты нестабильными.
    """
    fake_gemini = AsyncMock(return_value="Тестовый ответ от Gemini")  # TODO: какую строку вернёт «Gemini»?

    monkeypatch.setattr(
        requests_router_module,
        "get_answer_from_gemini",  # TODO: как называется функция в app/services/gemini.py?
        fake_gemini,
    )

    return fake_gemini


@pytest.fixture(autouse=True)
def disable_rate_limiter():
    """Отключает rate limiter во всех тестах по умолчанию.

    Иначе лимитер (общий для всего прогона pytest) начнёт
    возвращать 429 в тестах, которые вообще не про лимиты.
    """
    limiter = app.state.limiter
    original = limiter.enabled

    limiter.enabled = False

    yield

    limiter.enabled = original