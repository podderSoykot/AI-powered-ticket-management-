from datetime import date, datetime
from typing import Literal, Self

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

StaffRole = Literal["admin", "agent"]


class AgentProfileOut(BaseModel):
    profile_image_url: str
    national_id: str
    date_of_birth: date
    voter_id: str
    area: str
    thana: str
    post_office: str
    mobile_number: str

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime
    avatar_url: str | None = None
    agent_profile: AgentProfileOut | None = None

    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def _omit_missing_local_avatar(self) -> Self:
        from app.features.media.router import avatar_url_if_file_exists

        self.avatar_url = avatar_url_if_file_exists(self.avatar_url)
        return self


class UserSelfUpdate(BaseModel):
    """PATCH ``/users/me`` — change your own name, email, and/or password."""

    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("full_name", mode="before")
    @classmethod
    def strip_full_name(cls, v: object) -> object:
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v

    @model_validator(mode="after")
    def _need_change(self) -> Self:
        if self.email is None and self.full_name is None and self.password is None:
            raise ValueError("Provide at least one field to update")
        return self


class UserRolePatch(BaseModel):
    """Change a user's access role (admin UI)."""

    role: Literal["admin", "agent", "customer"]


class AgentProfileAdminPatch(BaseModel):
    """Partial update for an existing agent profile (admin only)."""

    profile_image_url: str | None = Field(default=None, min_length=8, max_length=2048)
    national_id: str | None = Field(default=None, min_length=1, max_length=64)
    date_of_birth: date | None = None
    voter_id: str | None = Field(default=None, min_length=1, max_length=64)
    area: str | None = Field(default=None, min_length=1, max_length=255)
    thana: str | None = Field(default=None, min_length=1, max_length=255)
    post_office: str | None = Field(default=None, min_length=1, max_length=255)
    mobile_number: str | None = Field(default=None, min_length=10, max_length=20)

    @field_validator(
        "profile_image_url",
        "national_id",
        "voter_id",
        "area",
        "thana",
        "post_office",
        "mobile_number",
        mode="before",
    )
    @classmethod
    def strip_strings(cls, v: object) -> object:
        if isinstance(v, str):
            s = v.strip()
            return s if s else None
        return v


class UserAdminUpdate(BaseModel):
    """Update login fields and/or agent KYC (admin). At least one field required."""

    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    agent_profile: AgentProfileAdminPatch | None = None

    @model_validator(mode="after")
    def _need_change(self) -> Self:
        if (
            self.email is None
            and self.full_name is None
            and self.password is None
            and self.agent_profile is None
        ):
            raise ValueError("Provide at least one field to update")
        return self


class AgentPhotoUploadOut(BaseModel):
    """Relative URL path stored on the agent profile and used with the API origin in clients."""

    profile_image_url: str


class AgentStaffProfileIn(BaseModel):
    """Required when an admin creates an **agent** account (not self-serve)."""

    profile_image_url: str = Field(
        min_length=8,
        max_length=2048,
        description="Image URL or API path from POST /admin/uploads/agent-photo",
    )
    national_id: str = Field(min_length=1, max_length=64, description="National / government ID number")
    date_of_birth: date
    voter_id: str = Field(min_length=1, max_length=64)
    area: str = Field(min_length=1, max_length=255)
    thana: str = Field(min_length=1, max_length=255)
    post_office: str = Field(min_length=1, max_length=255, description="Post office / postal area")
    mobile_number: str = Field(min_length=10, max_length=20)


class StaffUserCreate(BaseModel):
    """Create an admin or agent account (not self-serve registration). Agents need a full profile."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: StaffRole
    agent_profile: AgentStaffProfileIn | None = None

    @model_validator(mode="after")
    def _agent_profile_rules(self) -> Self:
        if self.role == "agent":
            if self.agent_profile is None:
                raise ValueError("agent_profile is required when role is agent")
        elif self.agent_profile is not None:
            raise ValueError("agent_profile must be omitted when role is admin")
        return self


class UserListPage(BaseModel):
    """Paginated admin user directory."""

    items: list[UserOut]
    total: int
    limit: int
    offset: int
