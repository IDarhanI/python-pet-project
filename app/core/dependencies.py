import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError

from app.core.config import config_obj
from app.core.security import ALGORITHM
from app.database.db import get_user_by_id
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    """Проверяет JWT и возвращает пользователя из БД.

    Подключается к защищённым эндпоинтам через Depends.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Не удалось подтвердить учётные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            config_obj.jwt_secret,
            algorithms=[ALGORITHM],
        )
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except InvalidTokenError:
        # Просроченный токен тоже попадает сюда — PyJWT проверяет exp сам
        raise credentials_exception from None

    user = await get_user_by_id(int(user_id))
    if user is None:
        # Токен валиден, но пользователя уже удалили из базы
        raise credentials_exception

    return user
