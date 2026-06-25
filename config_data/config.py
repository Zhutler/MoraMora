from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr

class Settings(BaseSettings):
    bot_token: SecretStr
    admin_id: int
    # fall-back значення для локальних тестів
    database_url: str = "sqlite+aiosqlite:///coffee_loyalty.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore" # Ігнорувати зайві системні змінні Railway
    )

config = Settings()