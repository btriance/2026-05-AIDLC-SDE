"""PBT-U1-01 through PBT-U1-08: AuthService property-based tests."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from jose import jwt

from app.core.config import get_settings
from app.models.user import User, UserRole
from app.services.auth_service import AuthService, pwd_context

auth = AuthService()

valid_password = st.text(min_size=8, max_size=128).filter(
    lambda s: s.strip() != "" and s.lower() != "password"
)
any_text = st.text(min_size=1, max_size=256)
roles = st.sampled_from(list(UserRole))


def make_user(role: UserRole = UserRole.employee) -> User:
    u = User.__new__(User)
    u.id = uuid.uuid4()
    u.username = "testuser"
    u.hashed_password = auth.hash_password("irrelevant")
    u.role = role
    u.created_at = datetime.utcnow()
    return u


# PBT-U1-01: hash round-trip — verify always returns True for correct password
@given(pwd=valid_password)
@settings(max_examples=25)
def test_hash_verify_round_trip(pwd):
    hashed = auth.hash_password(pwd)
    assert auth.verify_password(pwd, hashed) is True


# PBT-U1-02: hash output never equals plaintext
@given(pwd=any_text)
@settings(max_examples=50)
def test_hash_never_equals_plaintext(pwd):
    assert auth.hash_password(pwd) != pwd


# PBT-U1-03: wrong password always fails verification
@given(correct=valid_password, wrong=valid_password)
@settings(max_examples=25)
def test_wrong_password_always_fails(correct, wrong):
    assume(correct != wrong)
    hashed = auth.hash_password(correct)
    assert auth.verify_password(wrong, hashed) is False


# PBT-U1-04: same input produces different hashes (bcrypt salts are random)
@given(pwd=valid_password)
@settings(max_examples=10)
def test_salt_uniqueness(pwd):
    h1 = auth.hash_password(pwd)
    h2 = auth.hash_password(pwd)
    assert h1 != h2


# PBT-U1-05: user_id survives JWT round-trip
@given(role=roles)
@settings(max_examples=20)
def test_user_id_survives_jwt_round_trip(role):
    user = make_user(role)
    token = auth.create_access_token(user)
    token_data = auth.verify_token(token)
    assert token_data.user_id == user.id


# PBT-U1-06: role survives JWT round-trip
@given(role=roles)
@settings(max_examples=20)
def test_role_survives_jwt_round_trip(role):
    user = make_user(role)
    token = auth.create_access_token(user)
    token_data = auth.verify_token(token)
    assert token_data.role == role


# PBT-U1-07: expired tokens always rejected
@given(role=roles)
@settings(max_examples=10)
def test_expired_token_always_rejected(role):
    from fastapi import HTTPException

    settings_obj = get_settings()
    user = make_user(role)
    expire = datetime.now(timezone.utc) - timedelta(seconds=1)
    payload = {"sub": str(user.id), "role": role.value, "exp": expire}
    expired_token = jwt.encode(
        payload, settings_obj.jwt_secret_key, algorithm=settings_obj.jwt_algorithm
    )
    with pytest.raises(HTTPException) as exc_info:
        auth.verify_token(expired_token)
    assert exc_info.value.status_code == 401
    assert "expired" in exc_info.value.detail.lower()


# PBT-U1-08: tampered tokens always rejected
@given(role=roles)
@settings(max_examples=10)
def test_tampered_token_always_rejected(role):
    from fastapi import HTTPException

    user = make_user(role)
    token = auth.create_access_token(user)
    # Flip the last character
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(HTTPException) as exc_info:
        auth.verify_token(tampered)
    assert exc_info.value.status_code == 401
