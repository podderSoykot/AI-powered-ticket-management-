from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

StaffRole = Literal["admin", "agent"]


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class UserRolePatch(BaseModel):
    """Change a user's access role (admin UI)."""

    role: Literal["admin", "agent", "customer"]


class StaffUserCreate(BaseModel):
    """Create an admin or agent account (not self-serve registration)."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: StaffRole
