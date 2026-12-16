from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.dependencies import get_current_user
from app.core.limiter import limiter
from app.database.db import add_request_data, get_user_requests
from app.models.user import User
from app.schemas.request import (
    PromptRequest,
    PromptResponse,
    RequestsList,
)
from app.services.gemini import (
    GeminiRequestError,
    GeminiTimeoutError,
    GeminiUnavailableError,
    get_answer_from_gemini,
)

router = APIRouter()


@router.get(
    "/requests",
    response_model=RequestsList,
)
async def get_my_requests(
    request: Request,
    current_user: User = Depends(get_current_user),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
):
    user_ip_address = request.client.host

    user_requests = await get_user_requests(
        ip_address=user_ip_address,
        skip=skip,
        limit=limit,
    )

    return {"requests": user_requests}


@router.post(
    "/requests",
    response_model=PromptResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("5/minute")
async def send_prompt(
    request: Request,
    body: PromptRequest,
    current_user: User = Depends(get_current_user),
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
