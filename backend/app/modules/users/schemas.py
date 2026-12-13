"""Request and response bodies for users (contracts/api.md; data-model.md: users)."""

from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.modules.auth.passwords import validate_password_policy
from app.modules.users.models import Role, UserStatus

# data-model.md users.full_name: 2–100 chars, Hebrew allowed
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
# data-model.md users.username: 3–50 chars of [A-Za-z0-9._-]
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9._-]{3,50}$")
]
Password = Annotated[str, AfterValidator(validate_password_policy)]


class UserCreate(BaseModel):
    full_name: FullName
    username: Username
    password: Password
    role: Role


class UserUpdate(BaseModel):
    version: int
    full_name: FullName | None = None
    username: Username | None = None


class RoleChange(BaseModel):
    version: int
    role: Role


class VersionOnly(BaseModel):
    version: int


class PasswordReset(BaseModel):
    new_password: Password


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: Password


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    username: str
    role: Role
    status: UserStatus
    version: int
    created_at: datetime
    updated_at: datetime
