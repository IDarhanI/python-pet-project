from unittest.mock import AsyncMock

from fastapi import status

from app.main import app
from app.routers import requests as requests_router_module
from app.services.gemini import GeminiUnavailableError


async def test_get_requests_returns_empty_list(authorized_client):
    """GET /requests на пустой БД должен вернуть 200 и пустой список."""
    response = await authorized_client.get("/requests")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"requests": []}


async def test_post_request_saves_to_history(authorized_client, mock_gemini):
    """POST /requests должен вернуть ответ Gemini и сохранить запись в БД."""
    text_prompt = "Расскажи, что такое FastAPI"

    response = await authorized_client.post("/requests", json={"prompt": text_prompt})

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == {"answer": "Тестовый ответ от Gemini"}

    # Запись должна появиться в истории
    history = await authorized_client.get("/requests")
    assert history.status_code == status.HTTP_200_OK


async def test_post_request_with_empty_prompt_returns_422(
    authorized_client, mock_gemini
):
    """Пустой prompt должен отклоняться Pydantic до вызова Gemini."""
    response = await authorized_client.post("/requests", json={"prompt": ""})

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # Валидация должна отсечь запрос до похода в Gemini
    assert mock_gemini.await_count == 0


async def test_post_request_when_gemini_unavailable(authorized_client, monkeypatch):
    """Если Gemini недоступен, API должен вернуть 503."""
    failing_gemini = AsyncMock(side_effect=GeminiUnavailableError("Gemini недоступен"))
    monkeypatch.setattr(
        requests_router_module, "get_answer_from_gemini", failing_gemini
    )

    response = await authorized_client.post(
        "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
    )

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE


async def test_get_requests_pagination(authorized_client, mock_gemini):
    """История отдаётся от новых к старым, с учётом skip/limit."""
    prompts = ["Первый", "Второй", "Третий"]
    for prompt in prompts:
        response = await authorized_client.post("/requests", json={"prompt": prompt})
        assert response.status_code == status.HTTP_201_CREATED

    # Без параметров — все 3 записи, последняя созданная — первая в списке
    response = await authorized_client.get("/requests")
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 3
    assert [r["prompt"] for r in requests] == ["Третий", "Второй", "Первый"]
    assert all(r["response"] == "Тестовый ответ от Gemini" for r in requests)

    # limit=2 — две самые свежие записи
    response = await authorized_client.get("/requests", params={"limit": 2})
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 2
    assert [r["prompt"] for r in requests] == ["Третий", "Второй"]

    # skip=2&limit=1 — остаётся только самая старая запись
    response = await authorized_client.get("/requests", params={"skip": 2, "limit": 1})
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 1
    assert requests[0]["prompt"] == "Первый"


async def test_rate_limit_returns_429(authorized_client, mock_gemini, monkeypatch):
    """6-й POST за минуту должен вернуть 429."""
    monkeypatch.setattr(app.state.limiter, "enabled", True)

    for _ in range(5):
        response = await authorized_client.post(
            "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
        )
        assert response.status_code == status.HTTP_201_CREATED

    response = await authorized_client.post(
        "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
    )
    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS


async def test_requests_require_authorization(client):
    """Без токена эндпоинты истории должны отвечать 401."""
    get_response = await client.get("/requests")
    assert get_response.status_code == status.HTTP_401_UNAUTHORIZED

    post_response = await client.post("/requests", json={"prompt": "Привет"})
    assert post_response.status_code == status.HTTP_401_UNAUTHORIZED


async def test_users_see_only_their_own_history(
    authorized_client, second_authorized_client, mock_gemini
):
    """Каждый пользователь видит в истории только свои запросы."""
    response = await authorized_client.post(
        "/requests", json={"prompt": "Запрос первого пользователя"}
    )
    assert response.status_code == status.HTTP_201_CREATED

    response = await second_authorized_client.post(
        "/requests", json={"prompt": "Запрос второго пользователя"}
    )
    assert response.status_code == status.HTTP_201_CREATED

    first_history = (await authorized_client.get("/requests")).json()["requests"]
    assert [r["prompt"] for r in first_history] == ["Запрос первого пользователя"]

    second_history = (await second_authorized_client.get("/requests")).json()[
        "requests"
    ]
    assert [r["prompt"] for r in second_history] == ["Запрос второго пользователя"]
