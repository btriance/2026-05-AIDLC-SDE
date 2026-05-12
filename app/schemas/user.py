import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.user import UserRole


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str, info) -> str:
        if v.lower() == "password":
            raise ValueError("Password is too common")
        username = info.data.get("username", "")
        if username and v.lower() == username.lower():
            raise ValueError("Password cannot match username")
        return v


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    role: UserRole
    created_at: datetime
