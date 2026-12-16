from fastapi import APIRouter, HTTPException, status

from app.core.security import get_password_hash
from app.database.db import create_user, get_user_by_username
from app.schemas.user import UserCreate, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
)
async def register(body: UserCreate):
    existing_user = await get_user_by_username(body.username)
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        )

    hashed_password = get_password_hash(body.password)
    user = await create_user(
        username=body.username,
        hashed_password=hashed_password,
    )
    return user
