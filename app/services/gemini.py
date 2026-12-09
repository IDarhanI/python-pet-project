
import logging

from google import genai
from google.genai import errors, types

from app.core.config import config_obj


logger = logging.getLogger(__name__)

client = genai.Client(
    api_key=config_obj.gemini_api_key,
    http_options=types.HttpOptions(
        timeout=30_000,
    ),
)


class GeminiTimeoutError(Exception):
    """Время ожидания ответа Gemini истекло."""


class GeminiUnavailableError(Exception):
    """Сервис Gemini временно недоступен."""


class GeminiRequestError(Exception):
    """Gemini отклонил запрос."""


async def get_answer_from_gemini(prompt: str) -> str:
    logger.info("Отправляем запрос Gemini")

    try:
        response = await client.aio.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )

        answer = response.text

        if not answer:
            raise GeminiUnavailableError(
                "Gemini вернул пустой ответ"
            )

        logger.info("Получен ответ Gemini")

        return answer

    except errors.APIError as error:
        logger.exception("Ошибка API Gemini: %s", error)

        if error.code == 429 or error.code >= 500:
            raise GeminiUnavailableError(
                "Gemini временно недоступен"
            ) from error

        raise GeminiRequestError(
            "Gemini не смог обработать запрос"
        ) from error

    except GeminiUnavailableError:

        raise

    except Exception as error:
        logger.exception("Ошибка при обращении к Gemini")

        if (
            isinstance(error, TimeoutError)
            or "timeout" in type(error).__name__.lower()
        ):
            raise GeminiTimeoutError(
                "Истекло время ожидания ответа Gemini"
            ) from error

        raise GeminiUnavailableError(
            "Не удалось связаться с Gemini"
        ) from error
