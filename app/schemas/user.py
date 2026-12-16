from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    """Данные для регистрации. Только то, что присылает клиент."""

    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    """Публичное представление пользователя. Хеш пароля наружу не отдаём."""

    id: int
    username: str

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
