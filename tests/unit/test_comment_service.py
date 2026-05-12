"""PBT-U2-04, PBT-U2-05, PBT-U2-08: CommentService visibility property-based tests."""
import uuid

from hypothesis import given, settings
from hypothesis import strategies as st
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.ticket import Severity
from app.models.user import UserRole
from app.repositories.user_repository import user_repository
from app.schemas.comment import CommentCreate
from app.schemas.ticket import TicketCreate
from app.services.auth_service import auth_service
from app.services.comment_service import comment_service
from app.services.ticket_service import ticket_service

TEST_DB_URL = "sqlite:///:memory:"

valid_body = st.text(min_size=1, max_size=100).map(str.strip).filter(bool)


def make_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return Session(), engine


def make_employee(db):
    username = f"emp{uuid.uuid4().hex[:8]}"
    hashed = auth_service.hash_password("Testpass99!")
    return user_repository.create(db, username, hashed, UserRole.employee)


def make_agent(db):
    username = f"agent{uuid.uuid4().hex[:8]}"
    hashed = auth_service.hash_password("Agentpass99!")
    return user_repository.create(db, username, hashed, UserRole.support_agent)


def make_ticket(db, employee):
    data = TicketCreate(title="Ticket", description="Description", severity=Severity.low)
    return ticket_service.create_ticket(db, data, employee)


# PBT-U2-04: Internal comment is never returned to an employee
@given(valid_body)
@settings(max_examples=15)
def test_internal_comment_invisible_to_employee(body):
    db, engine = make_session()
    try:
        emp = make_employee(db)
        agent = make_agent(db)
        ticket = make_ticket(db, emp)
        # Agent adds internal comment
        data = CommentCreate(body=body, is_internal=True)
        comment_service.add_comment(db, ticket.id, data, agent)
        # Employee lists comments — must not see internal ones
        comments = comment_service.list_comments(db, ticket.id, emp)
        assert all(not c.is_internal for c in comments)
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-05: User-visible comment is returned to both employee and agent
@given(valid_body)
@settings(max_examples=15)
def test_user_visible_comment_visible_to_both(body):
    db, engine = make_session()
    try:
        emp = make_employee(db)
        agent = make_agent(db)
        ticket = make_ticket(db, emp)
        # Employee adds comment (always is_internal=False)
        data = CommentCreate(body=body, is_internal=False)
        comment = comment_service.add_comment(db, ticket.id, data, emp)
        # Both should see it
        emp_comments = comment_service.list_comments(db, ticket.id, emp)
        agent_comments = comment_service.list_comments(db, ticket.id, agent)
        assert any(c.id == comment.id for c in emp_comments)
        assert any(c.id == comment.id for c in agent_comments)
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-08: Employee is_internal always stored as False regardless of submitted value
@given(st.booleans())
@settings(max_examples=10)
def test_employee_is_internal_always_false(submitted_value):
    db, engine = make_session()
    try:
        emp = make_employee(db)
        make_agent(db)  # ensure agent exists for completeness
        ticket = make_ticket(db, emp)
        data = CommentCreate(body="Some comment body", is_internal=submitted_value)
        comment = comment_service.add_comment(db, ticket.id, data, emp)
        assert comment.is_internal is False
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
