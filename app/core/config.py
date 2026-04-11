from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Ticket Management"
    app_env: str = "development"
    app_port: int = 8000

    database_url: str = "postgresql+asyncpg://app_user:app_password@localhost:5432/ticket_db"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "replace_me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    ai_model_name: str = "mock-classifier-v1"

    # Comma-separated origins for browser clients (production). Dev often uses Vite proxy instead.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # If both are set and the database has no admin users yet, create one admin on startup.
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    def cors_origin_list(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]


settings = Settings()
