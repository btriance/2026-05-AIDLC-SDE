# Integration Test Execution — Support Ticket API

## Overview

Integration tests use FastAPI's `TestClient` with an in-memory SQLite database. No live server is required — the test client drives the full application stack (routers → services → repositories → DB) in-process.

The `conftest.py` fixtures handle all setup and teardown per test function.

---

## Prerequisites

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
```

---

## Run All Integration Tests

```bash
pytest tests/integration/ -v
```

### Run a Specific File
```bash
pytest tests/integration/test_auth_routes.py -v
pytest tests/integration/test_ticket_routes.py -v
pytest tests/integration/test_comment_routes.py -v
```

### Run a Specific Test Class
```bash
pytest tests/integration/test_ticket_routes.py::TestCreateTicket -v
pytest tests/integration/test_comment_routes.py::TestListComments -v
```

### Run the Full Test Suite (Unit + Integration)
```bash
pytest tests/ -v
```

---

## Integration Test Scenarios

### Auth ↔ Ticket Integration

**Scenario: Employee token authorizes ticket creation**
1. Register employee via `POST /auth/register`
2. Login via `POST /auth/login` → receive JWT
3. Create ticket via `POST /tickets/` with JWT → 201
4. Verify ticket in `GET /tickets/` → appears in list

**Scenario: Cross-unit role enforcement**
1. Login as agent → receive agent JWT
2. Attempt `POST /tickets/` with agent JWT → 403 (only employees create tickets)
3. Attempt `PATCH /tickets/{id}/status` with employee JWT → 403 (only agents update status)

### Ticket ↔ Comment Integration

**Scenario: Employee comment visibility isolation**
1. Register employee + agent
2. Employee creates ticket, agent adds internal comment
3. Employee calls `GET /tickets/{id}/comments` → internal comment absent
4. Agent calls `GET /tickets/{id}/comments` → internal comment present

**Scenario: Ticket ownership spans comment operations**
1. Employee A creates ticket
2. Employee B attempts `POST /tickets/{id}/comments` on A's ticket → 404
3. Employee B attempts `GET /tickets/{id}/comments` on A's ticket → 404

---

## Test Coverage by File

### `test_auth_routes.py` (UNIT-1)
| Class | Tests | Scenarios |
|---|---|---|
| `TestRegister` | 7 | Success, duplicate, weak password, password=username, invalid role |
| `TestLogin` | 4 | Success, wrong password, unknown user, anti-enumeration same message |
| `TestCurrentUser` | 4 | Valid token, no token, invalid token, malformed bearer |
| `TestRBAC` | 2 | Agent/employee role resolution |
| `TestHealth` | 1 | Health endpoint |

### `test_ticket_routes.py` (UNIT-2)
| Class | Tests | Scenarios |
|---|---|---|
| `TestCreateTicket` | 6 | Employee success, agent blocked, missing field, invalid severity, no auth, whitespace rejected |
| `TestListTickets` | 4 | Employee isolation, agent sees all, pagination, no auth |
| `TestGetTicket` | 5 | Own ticket, other's ticket (404), agent any, not found, malformed UUID |
| `TestUpdateStatus` | 4 | Agent success, employee blocked, invalid status, no auth |
| `TestAssignTicket` | 4 | Agent assigns, idempotent, employee blocked, no auth |

### `test_comment_routes.py` (UNIT-2)
| Class | Tests | Scenarios |
|---|---|---|
| `TestAddComment` | 9 | Employee own, employee other (404), agent public, agent internal, employee is_internal override, nonexistent ticket, no auth, empty body, whitespace body |
| `TestListComments` | 5 | Employee sees public only, agent sees all, employee other ticket (404), no auth, nonexistent ticket |

**Total integration tests**: 55

---

## Expected Results

```
tests/integration/test_auth_routes.py ................... (18 passed)
tests/integration/test_ticket_routes.py ..................... (23 passed)
tests/integration/test_comment_routes.py .............. (14 passed)

========================= 55 passed in X.Xs =========================
```

---

## Troubleshooting

### `401 Unauthorized` on authenticated tests
**Cause**: Token fixture not setting correct header, or `registered_*` fixture not running first.  
**Fix**: Verify fixture dependency chain — `employee_token` depends on `registered_employee`.

### `422 Unprocessable Entity` unexpectedly
**Cause**: Request body schema mismatch.  
**Fix**: Check that test JSON keys match Pydantic schema field names exactly.

### `500 Internal Server Error` in tests
**Cause**: Unhandled exception in app code.  
**Fix**: Set `raise_server_exceptions=True` in `TestClient` temporarily to see the real traceback:
```python
with TestClient(app, raise_server_exceptions=True) as c:
```
