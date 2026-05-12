import uuid

from pydantic import BaseModel

from app.models.user import UserRole


class TokenData(BaseModel):
    user_id: uuid.UUID
    role: UserRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
