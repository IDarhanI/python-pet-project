
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status

from db import (
    Base,
    engine,
    get_user_requests,
    add_request_data,
)
from gemini_client import (
    get_answer_from_gemini,
    GeminiTimeoutError,
    GeminiUnavailableError,
    GeminiRequestError,
)
from schemas import (
    PromptRequest,
    PromptResponse,
    RequestsList,
)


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


@app.get(
    "/requests",
    response_model=RequestsList,
)
async def get_my_requests(request: Request):
    user_ip_address = request.client.host

    user_requests = await get_user_requests(
        ip_address=user_ip_address
    )

    return {"requests": user_requests}


@app.post(
    "/requests",
    response_model=PromptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def send_prompt(
    request: Request,
    body: PromptRequest,
):
    user_ip_address = request.client.host

    try:
        answer = await get_answer_from_gemini(body.prompt)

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

    await add_request_data(
        ip_address=user_ip_address,
        prompt=body.prompt,
        response=answer,
    )

    return PromptResponse(answer=answer)
