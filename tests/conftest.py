import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.features.users.model import User
from main import app


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


async def _set_user_role(email: str, role: str) -> None:
    async with SessionLocal() as db:
        row = await db.execute(select(User).where(User.email == email))
        user = row.scalar_one()
        user.role = role
        await db.commit()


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
    asyncio.run(_set_user_role(email, "admin"))
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
