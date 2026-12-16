from unittest.mock import AsyncMock

from fastapi import status

from app.main import app
from app.routers import requests as requests_router_module
from app.services.gemini import GeminiUnavailableError


async def test_get_requests_returns_empty_list(client):
    """GET /requests на пустой БД должен вернуть 200 и пустой список."""
    response = await client.get("/requests")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"requests": []}


async def test_post_request_saves_to_history(client, mock_gemini):
    """POST /requests должен вернуть ответ Gemini и сохранить запись в БД."""
    text_prompt = "Расскажи, что такое FastAPI"

    response = await client.post("/requests", json={"prompt": text_prompt})

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == {"answer": "Тестовый ответ от Gemini"}

    # Запись должна появиться в истории
    history = await client.get("/requests")
    assert history.status_code == status.HTTP_200_OK


async def test_post_request_with_empty_prompt_returns_422(client, mock_gemini):
    """Пустой prompt должен отклоняться Pydantic до вызова Gemini."""
    response = await client.post("/requests", json={"prompt": ""})

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    # Валидация должна отсечь запрос до похода в Gemini
    assert mock_gemini.await_count == 0


async def test_post_request_when_gemini_unavailable(client, monkeypatch):
    """Если Gemini недоступен, API должен вернуть 503."""
    failing_gemini = AsyncMock(side_effect=GeminiUnavailableError("Gemini недоступен"))
    monkeypatch.setattr(
        requests_router_module, "get_answer_from_gemini", failing_gemini
    )

    response = await client.post(
        "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
    )

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE


async def test_get_requests_pagination(client, mock_gemini):
    """История отдаётся от новых к старым, с учётом skip/limit."""
    prompts = ["Первый", "Второй", "Третий"]
    for prompt in prompts:
        response = await client.post("/requests", json={"prompt": prompt})
        assert response.status_code == status.HTTP_201_CREATED

    # Без параметров — все 3 записи, последняя созданная — первая в списке
    response = await client.get("/requests")
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 3
    assert [r["prompt"] for r in requests] == ["Третий", "Второй", "Первый"]
    assert all(r["response"] == "Тестовый ответ от Gemini" for r in requests)

    # limit=2 — две самые свежие записи
    response = await client.get("/requests", params={"limit": 2})
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 2
    assert [r["prompt"] for r in requests] == ["Третий", "Второй"]

    # skip=2&limit=1 — остаётся только самая старая запись
    response = await client.get("/requests", params={"skip": 2, "limit": 1})
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 1
    assert requests[0]["prompt"] == "Первый"


async def test_rate_limit_returns_429(client, mock_gemini, monkeypatch):
    """6-й POST за минуту должен вернуть 429."""
    monkeypatch.setattr(app.state.limiter, "enabled", True)

    for _ in range(5):
        response = await client.post(
            "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
        )
        assert response.status_code == status.HTTP_201_CREATED

    response = await client.post(
        "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
    )
    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
