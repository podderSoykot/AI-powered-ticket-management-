import asyncio
import uuid

import asyncpg
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database_url import normalize_async_database_url
from main import app


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def _postgres_dsn_for_asyncpg() -> str:
    """Same server as the app, without SQLAlchemy's pool (avoids cross-event-loop issues)."""
    n = normalize_async_database_url(settings.database_url)
    return n.replace("postgresql+asyncpg://", "postgresql://", 1)


async def _set_user_role_standalone(email: str, role: str) -> None:
    conn = await asyncpg.connect(dsn=_postgres_dsn_for_asyncpg())
    try:
        await conn.execute('UPDATE users SET role = $1 WHERE email = $2', role, email)
    finally:
        await conn.close()


@pytest.fixture
def admin_auth_headers(client: TestClient) -> dict[str, str]:
    """Bearer token for a freshly registered user promoted to admin (for transport admin routes)."""
    email = f"pytest_admin_{uuid.uuid4().hex[:12]}@example.com"
    password = "testpass123"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Pytest Admin", "password": password},
    )
    assert reg.status_code == 200, reg.text
    asyncio.run(_set_user_role_standalone(email, "admin"))
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
