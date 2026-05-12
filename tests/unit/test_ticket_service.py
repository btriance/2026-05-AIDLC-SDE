"""PBT-U2-01 through PBT-U2-10: TicketService property-based tests."""
import uuid

import pytest
from fastapi import HTTPException
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.ticket import Severity, TicketStatus
from app.models.user import UserRole
from app.repositories.ticket_repository import ticket_repository
from app.repositories.user_repository import user_repository
from app.services.auth_service import auth_service
from app.services.ticket_service import ticket_service
from app.schemas.ticket import TicketCreate

TEST_DB_URL = "sqlite:///:memory:"

valid_username = st.text(
    min_size=3,
    max_size=20,
    alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd")),
).filter(lambda s: s.isalnum() and len(s) >= 3)

valid_title = st.text(min_size=1, max_size=50).map(str.strip).filter(bool)
valid_description = st.text(min_size=1, max_size=100).map(str.strip).filter(bool)
severity_strategy = st.sampled_from(list(Severity))
status_strategy = st.sampled_from(list(TicketStatus))


def make_session():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return Session(), engine


def make_employee(db, suffix=""):
    username = f"emp{suffix}{uuid.uuid4().hex[:6]}"
    hashed = auth_service.hash_password("Testpass99!")
    return user_repository.create(db, username, hashed, UserRole.employee)


def make_agent(db):
    username = f"agent{uuid.uuid4().hex[:6]}"
    hashed = auth_service.hash_password("Agentpass99!")
    return user_repository.create(db, username, hashed, UserRole.support_agent)


def make_ticket(db, employee, title="Title", description="Description", severity=Severity.medium):
    data = TicketCreate(title=title, description=description, severity=severity)
    return ticket_service.create_ticket(db, data, employee)


# PBT-U2-01: Ticket created by employee appears in their list
@given(severity_strategy)
@settings(max_examples=10)
def test_created_ticket_in_employee_list(severity):
    db, engine = make_session()
    try:
        employee = make_employee(db)
        ticket = make_ticket(db, employee, severity=severity)
        tickets = ticket_service.list_tickets(db, employee, skip=0, limit=100)
        assert any(t.id == ticket.id for t in tickets)
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-02: Ticket created by employee X is NOT in employee Y's list
@given(st.integers(min_value=1, max_value=3))
@settings(max_examples=10)
def test_ticket_not_in_other_employee_list(n_extra_tickets):
    db, engine = make_session()
    try:
        e1 = make_employee(db, "a")
        e2 = make_employee(db, "b")
        ticket = make_ticket(db, e1)
        for _ in range(n_extra_tickets):
            make_ticket(db, e2)
        e2_tickets = ticket_service.list_tickets(db, e2, skip=0, limit=100)
        assert not any(t.id == ticket.id for t in e2_tickets)
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-03: Agent sees all tickets regardless of creator
@given(st.integers(min_value=1, max_value=4))
@settings(max_examples=10)
def test_agent_sees_all_tickets(n_employees):
    db, engine = make_session()
    try:
        agent = make_agent(db)
        created_ids = set()
        for i in range(n_employees):
            emp = make_employee(db, str(i))
            t = make_ticket(db, emp)
            created_ids.add(t.id)
        agent_tickets = ticket_service.list_tickets(db, agent, skip=0, limit=100)
        agent_ids = {t.id for t in agent_tickets}
        assert created_ids.issubset(agent_ids)
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-06: Status update always refreshes updated_at and sets correct status
@given(status_strategy)
@settings(max_examples=10)
def test_status_update_refreshes_timestamp(new_status):
    db, engine = make_session()
    try:
        agent = make_agent(db)
        emp = make_employee(db)
        ticket = make_ticket(db, emp)
        original_updated_at = ticket.updated_at
        updated = ticket_service.update_status(db, ticket.id, new_status, agent)
        assert updated.status == new_status
        assert updated.updated_at >= original_updated_at
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-07: Assignment always sets assignee_id to acting agent's id
@settings(max_examples=20)
@given(st.just(None))
def test_assignment_sets_assignee_id(_):
    db, engine = make_session()
    try:
        agent = make_agent(db)
        emp = make_employee(db)
        ticket = make_ticket(db, emp)
        assigned = ticket_service.assign_ticket(db, ticket.id, agent)
        assert assigned.assignee_id == agent.id
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-09: Employee access to another employee's ticket raises HTTP 404
@given(st.integers(min_value=0, max_value=2))
@settings(max_examples=10)
def test_employee_cross_ticket_access_returns_404(_):
    db, engine = make_session()
    try:
        e1 = make_employee(db, "x")
        e2 = make_employee(db, "y")
        ticket = make_ticket(db, e1)
        with pytest.raises(HTTPException) as exc_info:
            ticket_service.get_ticket(db, ticket.id, e2)
        assert exc_info.value.status_code == 404
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# PBT-U2-10: Pagination returns correct window without duplicates
@given(st.integers(min_value=0, max_value=4), st.integers(min_value=1, max_value=3))
@settings(max_examples=20)
def test_pagination_correct_window(skip, limit):
    db, engine = make_session()
    try:
        agent = make_agent(db)
        emp = make_employee(db)
        total = 5
        for _ in range(total):
            make_ticket(db, emp)
        all_tickets = ticket_service.list_tickets(db, agent, skip=0, limit=100)
        page = ticket_service.list_tickets(db, agent, skip=skip, limit=limit)
        expected = all_tickets[skip: skip + limit]
        assert len(page) == len(expected)
        assert [t.id for t in page] == [t.id for t in expected]
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
