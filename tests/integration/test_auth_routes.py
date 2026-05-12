"""Integration tests for /auth endpoints."""
import pytest


class TestRegister:
    def test_register_success_employee(self, client):
        resp = client.post(
            "/auth/register",
            json={"username": "newuser", "password": "securepass1", "role": "employee"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["username"] == "newuser"
        assert data["role"] == "employee"
        assert "id" in data
        assert "created_at" in data
        assert "hashed_password" not in data  # SEC-API-02: never expose hash

    def test_register_success_agent(self, client):
        resp = client.post(
            "/auth/register",
            json={"username": "agentx", "password": "agentpass99", "role": "support_agent"},
        )
        assert resp.status_code == 201
        assert resp.json()["role"] == "support_agent"

    def test_register_duplicate_username(self, client):
        body = {"username": "dupuser", "password": "password123", "role": "employee"}
        client.post("/auth/register", json=body)
        resp = client.post("/auth/register", json=body)
        assert resp.status_code == 409
        assert "already registered" in resp.json()["detail"]

    def test_register_weak_password_too_short(self, client):
        resp = client.post(
            "/auth/register",
            json={"username": "user1", "password": "short", "role": "employee"},
        )
        assert resp.status_code == 422

    def test_register_password_equals_username(self, client):
        resp = client.post(
            "/auth/register",
            json={"username": "myname", "password": "myname", "role": "employee"},
        )
        assert resp.status_code == 422

    def test_register_password_is_password(self, client):
        resp = client.post(
            "/auth/register",
            json={"username": "user2", "password": "password", "role": "employee"},
        )
        assert resp.status_code == 422

    def test_register_invalid_role(self, client):
        resp = client.post(
            "/auth/register",
            json={"username": "user3", "password": "validpass1", "role": "admin"},
        )
        assert resp.status_code == 422


class TestLogin:
    def test_login_success(self, client, registered_employee, employee_credentials):
        resp = client.post(
            "/auth/login",
            data={
                "username": employee_credentials["username"],
                "password": employee_credentials["password"],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client, registered_employee, employee_credentials):
        resp = client.post(
            "/auth/login",
            data={
                "username": employee_credentials["username"],
                "password": "wrongpassword99",
            },
        )
        assert resp.status_code == 401
        # BR-AUTH-07: same message as unknown user
        assert resp.json()["detail"] == "Incorrect username or password"

    def test_login_unknown_user(self, client):
        resp = client.post(
            "/auth/login",
            data={"username": "nobody", "password": "doesnotmatter"},
        )
        assert resp.status_code == 401
        # BR-AUTH-07: same message as wrong password — prevents enumeration (T517)
        assert resp.json()["detail"] == "Incorrect username or password"

    def test_login_wrong_and_unknown_same_message(self, client, registered_employee, employee_credentials):
        wrong_pw = client.post(
            "/auth/login",
            data={"username": employee_credentials["username"], "password": "wrongpw99"},
        )
        unknown = client.post(
            "/auth/login",
            data={"username": "unknownxyz", "password": "wrongpw99"},
        )
        assert wrong_pw.json()["detail"] == unknown.json()["detail"]


class TestCurrentUser:
    def test_get_me_with_valid_token(self, client, employee_token, employee_credentials):
        resp = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {employee_token}"}
        )
        assert resp.status_code == 200
        assert resp.json()["username"] == employee_credentials["username"]
        assert "hashed_password" not in resp.json()

    def test_get_me_no_token(self, client):
        resp = client.get("/auth/me")
        assert resp.status_code == 401

    def test_get_me_invalid_token(self, client):
        resp = client.get("/auth/me", headers={"Authorization": "Bearer invalidtoken"})
        assert resp.status_code == 401

    def test_get_me_malformed_bearer(self, client):
        resp = client.get("/auth/me", headers={"Authorization": "NotBearer token"})
        assert resp.status_code == 401


class TestRBAC:
    def test_agent_token_resolves_correctly(self, client, agent_token, agent_credentials):
        resp = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {agent_token}"}
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "support_agent"

    def test_employee_token_resolves_correctly(self, client, employee_token):
        resp = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {employee_token}"}
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "employee"


class TestHealth:
    def test_health_check(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
