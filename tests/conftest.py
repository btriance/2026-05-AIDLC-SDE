import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models.user import UserRole
from app.services.auth_service import auth_service

TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine(
        TEST_DATABASE_URL, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine):
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def employee_credentials():
    return {"username": "testemployee", "password": "Testpass99", "role": "employee"}


@pytest.fixture
def agent_credentials():
    return {"username": "testagent", "password": "Agentpass99", "role": "support_agent"}


@pytest.fixture
def registered_employee(client, employee_credentials):
    resp = client.post("/auth/register", json=employee_credentials)
    assert resp.status_code == 201
    return resp.json()


@pytest.fixture
def registered_agent(client, agent_credentials):
    resp = client.post("/auth/register", json=agent_credentials)
    assert resp.status_code == 201
    return resp.json()


@pytest.fixture
def employee_token(client, employee_credentials, registered_employee):
    resp = client.post(
        "/auth/login",
        data={
            "username": employee_credentials["username"],
            "password": employee_credentials["password"],
        },
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


@pytest.fixture
def agent_token(client, agent_credentials, registered_agent):
    resp = client.post(
        "/auth/login",
        data={
            "username": agent_credentials["username"],
            "password": agent_credentials["password"],
        },
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


@pytest.fixture
def another_employee_credentials():
    return {"username": "otheremployee", "password": "Otherpass99", "role": "employee"}


@pytest.fixture
def another_registered_employee(client, another_employee_credentials):
    resp = client.post("/auth/register", json=another_employee_credentials)
    assert resp.status_code == 201
    return resp.json()


@pytest.fixture
def another_employee_token(client, another_employee_credentials, another_registered_employee):
    resp = client.post(
        "/auth/login",
        data={
            "username": another_employee_credentials["username"],
            "password": another_employee_credentials["password"],
        },
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


@pytest.fixture
def ticket_by_employee(client, employee_token, registered_employee):
    resp = client.post(
        "/tickets/",
        json={"title": "Test Ticket", "description": "A test ticket description", "severity": "medium"},
        headers={"Authorization": f"Bearer {employee_token}"},
    )
    assert resp.status_code == 201
    return resp.json()


@pytest.fixture
def ticket_id(ticket_by_employee):
    return ticket_by_employee["id"]
