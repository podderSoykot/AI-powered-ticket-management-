import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Ticket Management"
    app_env: str = "development"
    app_port: int = 8000

    # Env: ``DATABASE_URL``. Used for every DB access (``app.db.session`` → ``get_db`` / lifespan / scripts).
    database_url: str = "postgresql+asyncpg://app_user:app_password@localhost:5432/ticket_db"
    # SQLAlchemy async pool (raise under load if too small; lower if your DB has strict connection limits).
    db_pool_size: int = 5
    db_max_overflow: int = 10
    redis_url: str = "redis://localhost:6379/0"
    # Fail fast when Redis is down or far away (avoids multi-second hangs on trip search, etc.).
    redis_socket_connect_timeout: float = 2.0
    redis_socket_timeout: float = 2.0
    # Upper bound for individual cache read/write coroutines (belt-and-suspenders).
    redis_command_timeout: float = 2.0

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
    # Extra CORS match (regex). Covers:
    # - Vercel previews: ``*.vercel.app`` (production exact origin should still be in ``cors_origins``).
    # - Render host: ``*.onrender.com`` so **Swagger “Try it out”** on ``https://YOUR-SERVICE.onrender.com/docs``
    #   works (browser sends ``Origin: https://YOUR-SERVICE.onrender.com`` on JSON POST preflight).
    # Tighten on a private API (e.g. drop ``onrender``) if you do not host on Render.
    cors_origin_regex: str | None = (
        r"^https://((([a-z0-9][a-z0-9-]*\.)+vercel\.app)|([a-z0-9][a-z0-9-]*\.onrender\.com))$"
    )

    # On-disk store for admin-uploaded agent profile photos (served under /api/v1/media/...).
    media_root: Path = Path("uploads")

    # If both are set and the database has no admin users yet, create one admin on startup.
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Always merged into ``cors_origin_list()`` so a bad or partial ``CORS_ORIGINS`` on the host
    # (e.g. duplicate keys in .env, placeholder URLs) cannot drop the production Vercel UI.
    _CORS_FALLBACK_ORIGINS: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://ai-powered-ticket-management.vercel.app",
    )

    def cors_origin_list(self) -> list[str]:
        def _one(s: str) -> str:
            t = s.strip().strip('"').strip("'")
            return t.rstrip("/")

        parsed = [_one(x) for x in self.cors_origins.split(",") if _one(x)]
        # Render sets this to the public service URL (e.g. https://svc.onrender.com). Merging it
        # keeps Swagger “Try it out” working even if CORS_ORIGIN_REGEX was overridden incorrectly.
        render_public = _one(os.environ.get("RENDER_EXTERNAL_URL", ""))
        if render_public and not render_public.startswith("http"):
            render_public = f"https://{render_public.lstrip('/')}"
        extra: list[str] = [render_public] if render_public.startswith("https://") else []
        merged: list[str] = list(dict.fromkeys([*parsed, *extra, *self._CORS_FALLBACK_ORIGINS]))
        return merged

    @property
    def agent_photos_path(self) -> Path:
        return self.media_root / "agent_photos"

    @property
    def user_avatars_path(self) -> Path:
        return self.media_root / "user_avatars"


settings = Settings()
