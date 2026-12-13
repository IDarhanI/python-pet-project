from unittest.mock import AsyncMock

from fastapi import status  # статус-коды как константы: status.HTTP_200_OK

from app.main import app
from app.routers import requests as requests_router_module
from app.services.gemini import GeminiUnavailableError


async def test_get_requests_returns_empty_list(client):
    """GET /requests на пустой БД должен вернуть 200 и пустой список.

    Фикстура `client` сама создаёт чистую тестовую БД,
    поэтому Arrange-часть нам не нужна.
    """

    # Act: отправляем GET-запрос на эндпоинт истории запросов.
    response = await client.get("/requests")  # TODO: какой путь у эндпоинта?

    # Assert 1: проверяем HTTP-статус ответа.
    assert (
        response.status_code == status.HTTP_200_OK
    )  # TODO: какой статус ждём при успехе?

    # Assert 2: распарси тело ответа в Python-объект.
    body = response.json()

    # Assert 3: проверяем структуру ответа.
    # Открой app/schemas/request.py — как называется модель списка
    # и какой у неё единственный ключ?
    assert body == {"requests": []}  # TODO: каким должен быть ответ на пустой БД?


async def test_post_request_saves_to_history(client, mock_gemini):
    """POST /requests должен вернуть ответ Gemini и сохранить запись в БД."""

    text_prompt = "Расскажи, что такое FastAPI"

    # Act: отправляем POST с телом запроса.
    # Подсказка: у client.post второй аргумент json=...
    response = await client.post(
        "/requests", json={"prompt": text_prompt}
    )  # TODO: путь и поле тела (смотри PromptRequest)

    # Assert 1: статус. Подсказка: в роутере POST возвращает не 200.
    assert response.status_code == status.HTTP_201_CREATED

    # Assert 2: тело ответа — какой ключ и какое значение?
    assert response.json() == {"answer": "Тестовый ответ от Gemini"}  # TODO

    # Assert 3: проверяем, что запись попала в базу —
    # делаем GET на историю и смотрим, что там ровно одна запись
    # с нашим prompt'ом и ответом.
    history = await client.get("/requests")
    assert history.status_code == status.HTTP_200_OK


async def test_post_request_with_empty_prompt_returns_422(client, mock_gemini):
    """Пустой prompt должен отклоняться Pydantic до вызова Gemini."""

    response = await client.post(
        "/requests", json={"prompt": ""}
    )  # TODO: какой prompt «плохой»? (смотри PromptRequest)

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT  # TODO

    # Важная проверка: mock НЕ должен был быть вызван —
    # значит, валидация отсекла запрос до похода в Gemini.
    assert mock_gemini.await_count == 0


async def test_post_request_when_gemini_unavailable(client, monkeypatch):
    """Если Gemini недоступен, API должен вернуть 503."""

    failing_gemini = AsyncMock(
        side_effect=GeminiUnavailableError("Gemini недоступен")
    )  # TODO: импортируй исключение из app.services.gemini
    monkeypatch.setattr(
        requests_router_module, "get_answer_from_gemini", failing_gemini
    )  # TODO: те же два аргумента, что и в фикстуре mock_gemini

    response = await client.post(
        "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
    )

    assert (
        response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    )  # TODO: какой код маппится на GeminiUnavailableError в роутере?


async def test_get_requests_pagination(client, mock_gemini):
    """История должна отдаваться от новых к старым, с учётом skip/limit."""

    # Arrange: создай 3 записи с разными prompt'ами ("Первый", "Второй", "Третий")
    # через POST в цикле. Твой mock вернёт одинаковый ответ на все — это нормально,
    # различай записи по prompt.
    prompts = ["Первый", "Второй", "Третий"]
    for prompt in prompts:
        response = await client.post("/requests", json={"prompt": prompt})
        assert response.status_code == status.HTTP_201_CREATED

    # Act + Assert: GET /requests без параметров — все 3 записи,
    # порядок: последняя созданная первой в списке (почему? ответ в db.py, функция get_user_requests).
    response = await client.get("/requests")
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 3
    assert [r["prompt"] for r in requests] == ["Третий", "Второй", "Первый"]
    assert all(r["response"] == "Тестовый ответ от Gemini" for r in requests)

    # Act + Assert: GET /requests?limit=2 — ровно 2 записи, самые свежие.
    response = await client.get("/requests", params={"limit": 2})
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 2
    assert [r["prompt"] for r in requests] == ["Третий", "Второй"]

    # Act + Assert: GET /requests?skip=2&limit=1 — какая запись должна остаться?
    response = await client.get("/requests", params={"skip": 2, "limit": 1})
    assert response.status_code == status.HTTP_200_OK

    requests = response.json()["requests"]
    assert len(requests) == 1
    assert requests[0]["prompt"] == "Первый"


async def test_rate_limit_returns_429(client, mock_gemini, monkeypatch):
    """6-й POST за минуту должен вернуть 429."""

    monkeypatch.setattr(app.state.limiter, "enabled", True)

    # Отправь 5 POST — все должны пройти (какой статус?)
    for _ in range(5):
        response = await client.post(
            "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
        )
        assert response.status_code == status.HTTP_201_CREATED

    # 6-й запрос — должен получить 429.
    response = await client.post(
        "/requests", json={"prompt": "Расскажи, что такое FastAPI"}
    )
    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
