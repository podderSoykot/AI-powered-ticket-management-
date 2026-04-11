"""Optional dev admin (see settings.bootstrap_admin_*)."""

import logging

from sqlalchemy import select

from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.db.session import SessionLocal
from app.features.users.model import User

log = logging.getLogger(__name__)


async def ensure_bootstrap_admin() -> None:
    email = (settings.bootstrap_admin_email or "").strip()
    password = settings.bootstrap_admin_password
    if not email or not password:
        return
    async with SessionLocal() as db:
        row = await db.execute(select(User).where(User.email == email))
        existing = row.scalar_one_or_none()
        if existing is None:
            db.add(
                User(
                    email=email,
                    full_name="Administrator",
                    role="admin",
                    hashed_password=get_password_hash(password),
                )
            )
            await db.commit()
            log.info("Bootstrap admin created for %s", email)
            return
        if settings.app_env == "development" and existing.role == "admin":
            if not verify_password(password, existing.hashed_password):
                existing.hashed_password = get_password_hash(password)
                await db.commit()
                log.info("Bootstrap admin password synced from env for %s", email)
