"""Integration tests for /tickets/{id}/comments endpoints."""
import uuid


class TestAddComment:
    def test_employee_can_add_comment_to_own_ticket(
        self, client, employee_token, ticket_id
    ):
        resp = client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "This is a comment", "is_internal": False},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["body"] == "This is a comment"
        assert data["is_internal"] is False
        assert data["ticket_id"] == ticket_id

    def test_employee_cannot_add_comment_to_others_ticket(
        self,
        client,
        employee_token,
        registered_employee,
        another_employee_token,
        another_registered_employee,
    ):
        # Employee 1 creates a ticket
        r = client.post(
            "/tickets/",
            json={"title": "T", "description": "D", "severity": "low"},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        tid = r.json()["id"]
        # Employee 2 tries to comment on it
        resp = client.post(
            f"/tickets/{tid}/comments",
            json={"body": "Trying to comment"},
            headers={"Authorization": f"Bearer {another_employee_token}"},
        )
        assert resp.status_code == 404

    def test_agent_can_add_public_comment(self, client, agent_token, ticket_id):
        resp = client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Agent public note", "is_internal": False},
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 201
        assert resp.json()["is_internal"] is False

    def test_agent_can_add_internal_comment(self, client, agent_token, ticket_id):
        resp = client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Internal agent note", "is_internal": True},
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 201
        assert resp.json()["is_internal"] is True

    def test_employee_is_internal_forced_false(
        self, client, employee_token, ticket_id
    ):
        resp = client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Employee trying internal", "is_internal": True},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 201
        assert resp.json()["is_internal"] is False

    def test_add_comment_to_nonexistent_ticket(self, client, employee_token):
        fake_id = str(uuid.uuid4())
        resp = client.post(
            f"/tickets/{fake_id}/comments",
            json={"body": "Comment"},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 404

    def test_add_comment_no_auth(self, client, ticket_id):
        resp = client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Unauthenticated"},
        )
        assert resp.status_code == 401

    def test_empty_body_rejected(self, client, employee_token, ticket_id):
        resp = client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": ""},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 422

    def test_whitespace_body_rejected(self, client, employee_token, ticket_id):
        resp = client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "   "},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 422


class TestListComments:
    def test_employee_sees_public_not_internal(
        self, client, employee_token, agent_token, ticket_id
    ):
        # Agent adds internal comment
        client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Internal note", "is_internal": True},
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        # Agent adds public comment
        client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Public note", "is_internal": False},
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        # Employee lists — must see only public
        resp = client.get(
            f"/tickets/{ticket_id}/comments",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 200
        comments = resp.json()
        assert all(not c["is_internal"] for c in comments)
        assert any(c["body"] == "Public note" for c in comments)

    def test_agent_sees_all_comments(
        self, client, employee_token, agent_token, ticket_id
    ):
        client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Internal note", "is_internal": True},
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        client.post(
            f"/tickets/{ticket_id}/comments",
            json={"body": "Public note", "is_internal": False},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        resp = client.get(
            f"/tickets/{ticket_id}/comments",
            headers={"Authorization": f"Bearer {agent_token}"},
        )
        assert resp.status_code == 200
        comments = resp.json()
        assert any(c["is_internal"] for c in comments)
        assert any(not c["is_internal"] for c in comments)

    def test_employee_cannot_list_others_ticket_comments(
        self,
        client,
        employee_token,
        registered_employee,
        another_employee_token,
        another_registered_employee,
    ):
        r = client.post(
            "/tickets/",
            json={"title": "T", "description": "D", "severity": "low"},
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        tid = r.json()["id"]
        resp = client.get(
            f"/tickets/{tid}/comments",
            headers={"Authorization": f"Bearer {another_employee_token}"},
        )
        assert resp.status_code == 404

    def test_list_comments_no_auth(self, client, ticket_id):
        resp = client.get(f"/tickets/{ticket_id}/comments")
        assert resp.status_code == 401

    def test_list_comments_nonexistent_ticket(self, client, employee_token):
        fake_id = str(uuid.uuid4())
        resp = client.get(
            f"/tickets/{fake_id}/comments",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert resp.status_code == 404
