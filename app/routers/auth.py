from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.security import create_access_token, get_password_hash, verify_password
from app.database.db import create_user, get_user_by_username
from app.schemas.user import Token, UserCreate, UserOut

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


@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    # form_data — это НЕ json, а form-data с полями username и password.
    # FastAPI сам распарсит форму в объект благодаря Depends().

    user = await get_user_by_username(form_data.username)

    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},  # требование стандарта для 401
        )

    token = create_access_token(subject=str(user.id))
    return Token(access_token=token)
