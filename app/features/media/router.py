"""Public read access for uploaded media (unguessable filenames)."""

import mimetypes
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.config import settings

router = APIRouter(prefix="/media", tags=["media"])

_AGENT_PHOTO_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(jpe?g|png|webp)$",
    re.IGNORECASE,
)
_USER_AVATAR_RE = _AGENT_PHOTO_RE


def agent_photo_path(filename: str) -> Path | None:
    if not _AGENT_PHOTO_RE.match(filename):
        return None
    path = settings.agent_photos_path / filename
    if path.name != filename:
        return None
    return path


def user_avatar_path(filename: str) -> Path | None:
    if not _USER_AVATAR_RE.match(filename):
        return None
    path = settings.user_avatars_path / filename
    if path.name != filename:
        return None
    return path


def avatar_url_if_file_exists(avatar_url: str | None) -> str | None:
    """Return stored avatar URL only when the file exists on disk.

    Avoids clients embedding links that 404 after redeploy (ephemeral volume) or
    when the DB row outlives the upload directory.
    """
    if not avatar_url or not str(avatar_url).strip():
        return None
    u = str(avatar_url).strip().replace("\\", "/")
    if "/user-avatars/" not in u:
        return str(avatar_url).strip()
    fn = u.rsplit("/user-avatars/", 1)[-1].split("?", 1)[0]
    if not fn or "/" in fn:
        return None
    path = user_avatar_path(fn)
    if path is None or not path.is_file():
        return None
    return str(avatar_url).strip()


@router.get("/agent-photos/{filename}")
async def get_agent_photo(filename: str):
    path = agent_photo_path(filename)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    media_type, _ = mimetypes.guess_type(path.name)
    return FileResponse(path, media_type=media_type or "application/octet-stream")


@router.get("/user-avatars/{filename}")
async def get_user_avatar(filename: str):
    path = user_avatar_path(filename)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    media_type, _ = mimetypes.guess_type(path.name)
    return FileResponse(path, media_type=media_type or "application/octet-stream")
