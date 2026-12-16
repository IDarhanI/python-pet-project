from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import config_obj

# Создаём один объект на весь модуль:
# recommended() выбирает актуальный безопасный алгоритм (Argon2)
password_hash = PasswordHash.recommended()


def get_password_hash(password: str) -> str:
    """Превращает открытый пароль в хеш для хранения в БД."""
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверяет введённый пароль против хеша из БД."""
    return password_hash.verify(plain_password, hashed_password)


ALGORITHM = "HS256"  # алгоритм подписи: симметричный, один секрет на подпись и проверку


def create_access_token(subject: str) -> str:
    """Выпускает подписанный JWT с сроком жизни."""
    expire = datetime.now(UTC) + timedelta(
        minutes=config_obj.access_token_expire_minutes
    )

    payload = {
        "sub": subject,  # стандартный claim: subject — кого идентифицирует токен
        "exp": expire,  # стандартный claim: expiration time
    }

    return jwt.encode(
        payload,
        config_obj.jwt_secret,
        algorithm=ALGORITHM,
    )
