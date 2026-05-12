"""Integration tests for /tickets endpoints."""
import pytest


TICKET_PAYLOAD = {
    "title": "Login page broken",
    "description": "The login page returns a 500 error",
    "severity": "high",
}


class TestCreateTicket:
    def test_employee_can_create_ticket(self, client, employee_token):
        resp = client.post(
            "/tickets/",
            json=TICKET_PAYLOAD,
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == TICKET_PAYLOAD["title"]
        assert data["severity"] == "high"
        assert data["status"] == "open"
        assert data["assignee_id"] is None
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_agent_cannot_create_ticket(self, client, agent_token):
        resp = client.post(
            "/tickets/",
            json=TICKET_PAYLOAD,
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 403

    def test_create_ticket_missing_title(self, client, employee_token):
        resp = client.post(
            "/tickets/",
            json={"description": "desc", "severity": "low"},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 422

    def test_create_ticket_invalid_severity(self, client, employee_token):
        resp = client.post(
            "/tickets/",
            json={"title": "T", "description": "D", "severity": "critical"},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 422

    def test_create_ticket_no_auth(self, client):
        resp = client.post("/tickets/", json=TICKET_PAYLOAD)
        assert resp.status_code == 401

    def test_create_ticket_whitespace_title_rejected(self, client, employee_token):
        resp = client.post(
            "/tickets/",
            json={"title": "   ", "description": "desc", "severity": "low"},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 422


class TestListTickets:
    def test_employee_only_sees_own_tickets(
        self,
        client,
        employee_token,
        registered_employee,
        another_employee_token,
        another_registered_employee,
    ):
        # Employee 1 creates a ticket
        resp1 = client.post(
            "/tickets/",
            json=TICKET_PAYLOAD,
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp1.status_code == 201
        ticket_id = resp1.json()["id"]

        # Employee 2 lists — must NOT see employee 1's ticket
        resp2 = client.get(
            "/tickets/",
            headers={"Authorization": f"Bearer {another_employee_token}"},
        )
        assert resp2.status_code == 200
        ids = [t["id"] for t in resp2.json()]
        assert ticket_id not in ids

    def test_agent_sees_all_tickets(
        self,
        client,
        employee_token,
        registered_employee,
        another_employee_token,
        another_registered_employee,
        agent_token,
    ):
        # Two employees each create a ticket
        r1 = client.post(
            "/tickets/", json=TICKET_PAYLOAD,
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        r2 = client.post(
            "/tickets/",
            json={"title": "Another", "description": "desc", "severity": "low"},
            headers={"Authorization": f"Bearer {another_employee_token}"},
        )
        assert r1.status_code == 201
        assert r2.status_code == 201
        id1, id2 = r1.json()["id"], r2.json()["id"]

        agent_resp = client.get(
            "/tickets/", headers={"Authorization": f"Bearer {agent_token}"}
        )
        assert agent_resp.status_code == 200
        ids = [t["id"] for t in agent_resp.json()]
        assert id1 in ids
        assert id2 in ids

    def test_pagination_skip_limit(self, client, employee_token, registered_employee, agent_token):
        for i in range(3):
            client.post(
                "/tickets/",
                json={"title": f"Ticket {i}", "description": "desc", "severity": "low"},
                headers={"Authorization": f"Bearer {employee_token}"},
            )
        resp = client.get(
            "/tickets/?skip=1&limit=1",
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_list_no_auth(self, client):
        resp = client.get("/tickets/")
        assert resp.status_code == 401


class TestGetTicket:
    def test_employee_gets_own_ticket(self, client, employee_token, ticket_by_employee):
        tid = ticket_by_employee["id"]
        resp = client.get(
            f"/tickets/{tid}",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["id"] == tid

    def test_employee_cannot_get_others_ticket(
        self,
        client,
        employee_token,
        registered_employee,
        another_employee_token,
        another_registered_employee,
    ):
        # Employee 1 creates ticket
        r = client.post(
            "/tickets/",
            json=TICKET_PAYLOAD,
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        tid = r.json()["id"]
        # Employee 2 tries to get it
        resp = client.get(
            f"/tickets/{tid}",
            headers={"Authorization": f"Bearer {another_employee_token}"},
        )
        assert resp.status_code == 404

    def test_agent_gets_any_ticket(self, client, ticket_by_employee, agent_token):
        tid = ticket_by_employee["id"]
        resp = client.get(
            f"/tickets/{tid}",
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 200

    def test_ticket_not_found(self, client, agent_token):
        import uuid
        fake_id = str(uuid.uuid4())
        resp = client.get(
            f"/tickets/{fake_id}",
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 404

    def test_malformed_uuid(self, client, employee_token):
        resp = client.get(
            "/tickets/not-a-uuid",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 422


class TestUpdateStatus:
    def test_agent_can_update_status(self, client, ticket_by_employee, agent_token):
        tid = ticket_by_employee["id"]
        resp = client.patch(
            f"/tickets/{tid}/status",
            json={"status": "in_progress"},
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_employee_cannot_update_status(self, client, ticket_by_employee, employee_token):
        tid = ticket_by_employee["id"]
        resp = client.patch(
            f"/tickets/{tid}/status",
            json={"status": "resolved"},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 403

    def test_invalid_status_value(self, client, ticket_by_employee, agent_token):
        tid = ticket_by_employee["id"]
        resp = client.patch(
            f"/tickets/{tid}/status",
            json={"status": "deleted"},
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 422

    def test_update_status_no_auth(self, client, ticket_by_employee):
        tid = ticket_by_employee["id"]
        resp = client.patch(f"/tickets/{tid}/status", json={"status": "resolved"})
        assert resp.status_code == 401


class TestAssignTicket:
    def test_agent_can_assign_ticket(self, client, ticket_by_employee, agent_token, registered_agent):
        tid = ticket_by_employee["id"]
        resp = client.patch(
            f"/tickets/{tid}/assign",
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["assignee_id"] == registered_agent["id"]

    def test_assign_idempotent(self, client, ticket_by_employee, agent_token, registered_agent):
        tid = ticket_by_employee["id"]
        r1 = client.patch(
            f"/tickets/{tid}/assign",
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        r2 = client.patch(
            f"/tickets/{tid}/assign",
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json()["assignee_id"] == r2.json()["assignee_id"]

    def test_employee_cannot_assign(self, client, ticket_by_employee, employee_token):
        tid = ticket_by_employee["id"]
        resp = client.patch(
            f"/tickets/{tid}/assign",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 403

    def test_assign_no_auth(self, client, ticket_by_employee):
        tid = ticket_by_employee["id"]
        resp = client.patch(f"/tickets/{tid}/assign")
        assert resp.status_code == 401
