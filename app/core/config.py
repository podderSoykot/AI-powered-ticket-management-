from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Ticket Management"
    app_env: str = "development"
    app_port: int = 8000

    # Env: ``DATABASE_URL``. Used for every DB access (``app.db.session`` → ``get_db`` / lifespan / scripts).
    database_url: str = "postgresql+asyncpg://app_user:app_password@localhost:5432/ticket_db"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "replace_me"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    ai_model_name: str = "mock-classifier-v1"
    # Optional: set ``OPENAI_API_KEY`` to use OpenAI for support-ticket classification (JSON mode).
    openai_api_key: str | None = None
    openai_chat_model: str = "gpt-4o-mini"

    # Comma-separated origins for browser clients (no wildcards). Includes production UI on Vercel.
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://ai-powered-ticket-management.vercel.app"
    )
    # Optional extra CORS match (regex), e.g. Vercel previews: ``https://.*\\.vercel\\.app``
    # or Render: ``https://.*\\.onrender\\.com`` — set via ``CORS_ORIGIN_REGEX``.
    cors_origin_regex: str | None = None

    # On-disk store for admin-uploaded agent profile photos (served under /api/v1/media/...).
    media_root: Path = Path("uploads")

    # If both are set and the database has no admin users yet, create one admin on startup.
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    def cors_origin_list(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

    @property
    def agent_photos_path(self) -> Path:
        return self.media_root / "agent_photos"

    @property
    def user_avatars_path(self) -> Path:
        return self.media_root / "user_avatars"


settings = Settings()
