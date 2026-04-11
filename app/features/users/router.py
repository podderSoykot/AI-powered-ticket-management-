import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import get_db
from app.features.media.router import user_avatar_path
from app.features.users.model import User
from app.features.users.schemas import UserOut, UserSelfUpdate

router = APIRouter(prefix="/users", tags=["users"])

_MAX_AVATAR_BYTES = 2 * 1024 * 1024
_ALLOWED_AVATAR_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp"})


def _unlink_user_avatar_at_url(url: str | None) -> None:
    if not url or "/media/user-avatars/" not in url.replace("\\", "/"):
        return
    fn = url.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    path = user_avatar_path(fn)
    if path is not None and path.is_file():
        path.unlink()


@router.get("/me", response_model=UserOut)
async def me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User)
        .options(selectinload(User.agent_profile))
        .where(User.id == current_user.id)
    )
    return result.scalar_one()


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: UserSelfUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update your display name, login email, and/or password."""
    user = await db.get(User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.email is not None:
        new_email = str(payload.email).strip()
        clash = await db.execute(select(User).where(User.email == new_email, User.id != user.id))
        if clash.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered")
        user.email = new_email

    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()

    if payload.password is not None:
        user.hashed_password = get_password_hash(payload.password)

    await db.commit()
    result = await db.execute(
        select(User)
        .options(selectinload(User.agent_profile))
        .where(User.id == user.id)
    )
    return result.scalar_one()


@router.post("/me/avatar", response_model=UserOut)
async def upload_me_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a profile photo (JPEG, PNG, WebP, max 2 MB). Shown on printable bus tickets."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing file name")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in _ALLOWED_AVATAR_EXTS:
        raise HTTPException(status_code=400, detail="Allowed image types: JPEG, PNG, WebP")
    ctype = (file.content_type or "").lower()
    if not ctype.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    data = await file.read()
    if len(data) > _MAX_AVATAR_BYTES:
        raise HTTPException(status_code=413, detail="Image too large (max 2 MB)")

    if data.startswith(b"\xff\xd8\xff"):
        pass
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        pass
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        pass
    else:
        raise HTTPException(status_code=400, detail="Unrecognized image data (JPEG, PNG, or WebP)")

    user = await db.get(User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    stored_suffix = ".jpg" if suffix == ".jpeg" else suffix
    name = f"{uuid.uuid4()}{stored_suffix}"
    dest = settings.user_avatars_path / name
    settings.user_avatars_path.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

    old_url = user.avatar_url
    url = f"/api/v1/media/user-avatars/{name}"
    user.avatar_url = url
    await db.commit()
    _unlink_user_avatar_at_url(old_url)

    result = await db.execute(
        select(User)
        .options(selectinload(User.agent_profile))
        .where(User.id == user.id)
    )
    return result.scalar_one()
