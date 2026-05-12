"""PBT-U1-09 through PBT-U1-11: UserRepository property-based tests."""
import uuid

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, initialize, rule
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.services.auth_service import auth_service

repo = UserRepository()

TEST_DB_URL = "sqlite:///:memory:"

valid_username = st.text(min_size=1, max_size=50).filter(str.strip).map(str.strip)
valid_password = st.text(min_size=8, max_size=128)
roles = st.sampled_from(list(UserRole))


def make_test_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session(), engine


# PBT-U1-09: DB write/read round-trip preserves all fields
@given(username=valid_username, password=valid_password, role=roles)
@settings(max_examples=25)
def test_db_write_read_round_trip(username, password, role):
    session, engine = make_test_session()
    try:
        hashed = auth_service.hash_password(password)
        created = repo.create(session, username, hashed, role)
        found = repo.find_by_id(session, created.id)
        assert found is not None
        assert found.username == username
        assert found.hashed_password == hashed
        assert found.role == role
        assert found.id == created.id
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U1-10: creating two users with same username raises IntegrityError
@given(username=valid_username, role=roles)
@settings(max_examples=20)
def test_username_uniqueness_enforced(username, role):
    session, engine = make_test_session()
    try:
        hashed = auth_service.hash_password("password1!")
        repo.create(session, username, hashed, role)
        with pytest.raises(IntegrityError):
            repo.create(session, username, hashed, role)
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U1-11: Stateful test — sequences of register operations maintain uniqueness
class UserRegistrationMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=self.engine)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()
        self.registered_usernames: set[str] = set()
        self.repo = UserRepository()

    @initialize()
    def setup(self):
        pass

    @rule(
        username=valid_username,
        role=roles,
    )
    def register_user(self, username, role):
        hashed = auth_service.hash_password("password1!")
        if username in self.registered_usernames:
            with pytest.raises(IntegrityError):
                self.repo.create(self.session, username, hashed, role)
            self.session.rollback()
        else:
            self.repo.create(self.session, username, hashed, role)
            self.registered_usernames.add(username)
            # Verify all registered usernames are still uniquely findable
            for uname in self.registered_usernames:
                found = self.repo.find_by_username(self.session, uname)
                assert found is not None
                assert found.username == uname

    def teardown(self):
        self.session.close()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()


TestUserRegistration = UserRegistrationMachine.TestCase
