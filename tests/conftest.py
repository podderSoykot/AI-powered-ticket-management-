import asyncio
import ssl
import uuid
from urllib.parse import parse_qs, unquote, urlparse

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


def _asyncpg_connect_kwargs() -> dict:
    """Build kwargs for ``asyncpg.connect`` — avoids DSN ``ssl=`` vs driver conflicts and SQLAlchemy pool loops."""
    n = normalize_async_database_url(settings.database_url)
    n = n.replace("postgresql+asyncpg://", "postgresql://", 1)
    p = urlparse(n)

    def _q(name: str) -> str:
        q = parse_qs(p.query)
        for k, vals in q.items():
            if k.lower() == name.lower() and vals:
                return vals[0].strip().lower()
        return ""

    ssl_raw = _q("ssl") or _q("sslmode")
    use_ssl = ssl_raw in ("require", "verify-full", "verify-ca", "true", "1")

    ssl_arg: bool | ssl.SSLContext = False
    if use_ssl:
        # Match common ``sslmode=require`` behavior: TLS without Python CA verification
        # (managed Postgres often uses chains that fail ``ssl=True`` in asyncpg).
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        ssl_arg = ctx

    return {
        "user": unquote(p.username or ""),
        "password": unquote(p.password or ""),
        "host": p.hostname or "localhost",
        "port": int(p.port) if p.port else 5432,
        "database": (p.path or "/").lstrip("/") or "postgres",
        "ssl": ssl_arg,
    }


async def _set_user_role_standalone(email: str, role: str) -> None:
    conn = await asyncpg.connect(**_asyncpg_connect_kwargs())
    try:
        await conn.execute("UPDATE users SET role = $1 WHERE email = $2", role, email)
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
