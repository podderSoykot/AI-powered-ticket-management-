from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.features.users.model import User
from app.features.users.schemas import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return current_user
