import os

# До импорта приложения: чтобы конфиг не требовал реальный .env в тестах.
# Важно: импорт app тянет за собой config_obj, поэтому переменные
# окружения выставляются строго раньше всех импортов из app.*.
# Минимум 32 байта — иначе PyJWT предупреждает о небезопасной длине HMAC-ключа
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-tests-only-32bytes")
os.environ.setdefault("GEMINI_API_KEY", "test-api-key")

from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.database import db as db_module
from app.database.base import Base
from app.main import app
from app.routers import requests as requests_router_module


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


async def _register_and_login(client, username: str, password: str):
    """Регистрирует пользователя и ставит клиенту Authorization-заголовок."""
    await client.post(
        "/auth/register",
        json={"username": username, "password": password},
    )

    # /auth/login принимает form-data (стандарт OAuth2), поэтому data=, а не json=
    login_response = await client.post(
        "/auth/login",
        data={"username": username, "password": password},
    )
    token = login_response.json()["access_token"]

    # Заголовок по умолчанию: уйдёт с каждым запросом этого клиента
    client.headers["Authorization"] = f"Bearer {token}"

    return client


@pytest_asyncio.fixture
async def authorized_client(client):
    """Клиент, авторизованный под первым тестовым пользователем."""
    return await _register_and_login(client, "testuser", "testpassword123")


@pytest_asyncio.fixture
async def second_authorized_client(test_db):
    """Клиент, авторизованный под вторым тестовым пользователем.

    Отдельный AsyncClient: у каждого пользователя свой токен
    в заголовке по умолчанию.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        await _register_and_login(ac, "seconduser", "secondpassword123")
        yield ac


@pytest.fixture
def mock_gemini(monkeypatch):
    """Подменяет вызов Gemini фейковым ответом.

    Тесты не должны ходить в реальный API Google: это медленно,
    платно и делает тесты нестабильными.
    """
    fake_gemini = AsyncMock(return_value="Тестовый ответ от Gemini")

    monkeypatch.setattr(
        requests_router_module,
        "get_answer_from_gemini",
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
