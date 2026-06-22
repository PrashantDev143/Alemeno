from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@db:5432/txnpipeline"
    SYNC_DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@db:5432/txnpipeline"
    REDIS_URL: str = "redis://redis:6379/0"
    GEMINI_API_KEY: str = ""

    CELERY_BROKER_URL: str = "redis://redis:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/1"


settings = Settings()
