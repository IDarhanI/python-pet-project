
from contextlib import asynccontextmanager

from fastapi import FastAPI, Body, Request, HTTPException, status

from db import Base, engine, get_user_requests, add_request_data
from gemini_client import (
    get_answer_from_gemini,
    GeminiTimeoutError,
    GeminiUnavailableError,
    GeminiRequestError,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    print("Все таблицы созданы")
    yield


app = FastAPI(
    title="Мой старт",
    lifespan=lifespan,
)


@app.get("/requests")
def get_my_requests(request: Request):
    user_ip_address = request.client.host

    user_requests = get_user_requests(
        ip_address=user_ip_address
    )

    return {"requests": user_requests}


@app.post(
    "/requests",
    status_code=status.HTTP_201_CREATED,
)
def send_prompt(
    request: Request,
    prompt: str = Body(embed=True),
):
    user_ip_address = request.client.host

    try:
        answer = get_answer_from_gemini(prompt)

    except GeminiTimeoutError as error:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(error),
        ) from error

    except GeminiUnavailableError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(error),
        ) from error

    except GeminiRequestError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        ) from error

    add_request_data(
        ip_address=user_ip_address,
        prompt=prompt,
        response=answer,
    )

    return {"answer": answer}
