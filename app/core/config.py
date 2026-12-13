from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    gemini_api_key: str
    database_url: str = "sqlite+aiosqlite:///requests.db"
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


config_obj = Config()
