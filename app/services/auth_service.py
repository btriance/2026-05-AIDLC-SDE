import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import ExpiredSignatureError, JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User, UserRole
from app.repositories.user_repository import user_repository
from app.schemas.token import TokenData

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

# Pre-computed dummy hash for constant-time verification when user is not found (T73)
DUMMY_HASH = pwd_context.hash("__dummy_timing_password_not_a_real_hash__")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


class AuthService:
    def hash_password(self, plain: str) -> str:
        return pwd_context.hash(plain)

    def verify_password(self, plain: str, hashed: str) -> bool:
        return pwd_context.verify(plain, hashed)

    def authenticate_user(
        self, db: Session, username: str, password: str
    ) -> Optional[User]:
        user = user_repository.find_by_username(db, username)
        if user is None:
            # Always run bcrypt to prevent timing oracle (T73, SEC-AUTH-07)
            self.verify_password(password, DUMMY_HASH)
            logger.warning("auth_failure", extra={"reason": "user_not_found"})
            return None
        if not self.verify_password(password, user.hashed_password):
            logger.warning("auth_failure", extra={"reason": "wrong_password"})
            return None
        return user

    def create_access_token(self, user: User) -> str:
        settings = get_settings()
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=settings.jwt_expire_minutes
        )
        payload = {
            "sub": str(user.id),
            "role": user.role.value,
            "exp": expire,
        }
        return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    def verify_token(self, token: str) -> TokenData:
        settings = get_settings()
        credentials_exc = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            user_id_str: str = payload.get("sub")
            role_str: str = payload.get("role")
            if user_id_str is None or role_str is None:
                raise credentials_exc
            return TokenData(user_id=uuid.UUID(user_id_str), role=UserRole(role_str))
        except ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has expired",
                headers={"WWW-Authenticate": "Bearer"},
            )
        except (JWTError, ValueError):
            raise credentials_exc


auth_service = AuthService()
