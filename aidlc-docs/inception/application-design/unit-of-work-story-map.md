# Unit of Work — Requirement Map

**Note**: User Stories stage was skipped (clear spec, user approved without stories). This document maps **Functional Requirements** (from requirements.md) to units of work instead.

---

## UNIT-1: Foundation — Requirement Coverage

| Requirement | Description | Coverage |
|---|---|---|
| FR-03 | User registration / seed data | seed.py + POST /auth/register |
| FR-01 | JWT authentication — login endpoint | POST /auth/login, AuthService |
| FR-01 | JWT validation on every protected request | get_current_user dependency |
| FR-02 | Role-based authorization (role in JWT) | require_agent dependency, User.role field |
| NFR-01 | Python + FastAPI + SQLite + Alembic | Project scaffolding, database.py |
| NFR-05 | DB schema + migrations + seed data | alembic/, seed.py |
| NFR-06 | Docker Compose local dev | Dockerfile, docker-compose.yml, .env.example |
| NFR-07 | Settings from environment variables | app/config.py (pydantic-settings) |

---

## UNIT-2: Ticket & Comment API — Requirement Coverage

| Requirement | Description | Coverage |
|---|---|---|
| FR-04 | Employee creates ticket | POST /tickets |
| FR-05 | Ticket listing (role-filtered) | GET /tickets — employees see own; agents see all |
| FR-06 | Ticket detail (ownership enforced) | GET /tickets/{id} — employees get 404 if not owner |
| FR-07 | Agent updates ticket status | PATCH /tickets/{id}/status |
| FR-08 | Agent assigns ticket to self | PATCH /tickets/{id}/assign |
| FR-09 | Comment creation (with ownership check) | POST /tickets/{id}/comments |
| FR-10 | Comment data model | CommentRepository, Comment schema |
| FR-11 | Internal note visibility filtering | CommentService — include_internal flag |
| FR-12 | REST API with JSON | All endpoints; Pydantic schemas |
| NFR-02 | Rate limiting per route | @limiter.limit() on all ticket/comment endpoints |
| NFR-03 | Property-based testing (Hypothesis) | tests/property/ — all PBT rules enforced |
| NFR-04 | SD Elements countermeasures applied | Incorporated during NFR Requirements + Design |

---

## Complete Requirement Coverage Verification

| FR / NFR | Assigned Unit | Status |
|---|---|---|
| FR-01 (auth) | UNIT-1 | Covered |
| FR-02 (roles) | UNIT-1 | Covered |
| FR-03 (seed) | UNIT-1 | Covered |
| FR-04 (create ticket) | UNIT-2 | Covered |
| FR-05 (list tickets) | UNIT-2 | Covered |
| FR-06 (ticket detail) | UNIT-2 | Covered |
| FR-07 (status update) | UNIT-2 | Covered |
| FR-08 (assignment) | UNIT-2 | Covered |
| FR-09 (comments) | UNIT-2 | Covered |
| FR-10 (comment model) | UNIT-2 | Covered |
| FR-11 (visibility rules) | UNIT-2 | Covered |
| FR-12 (REST + JSON) | Both | Covered |
| NFR-01 (tech stack) | UNIT-1 | Covered |
| NFR-02 (rate limiting) | UNIT-2 | Covered |
| NFR-03 (PBT) | UNIT-2 | Covered |
| NFR-04 (SD Elements) | UNIT-1 NFR stage + UNIT-2 | Covered |
| NFR-05 (DB + migrations) | UNIT-1 | Covered |
| NFR-06 (Docker Compose) | UNIT-1 | Covered |
| NFR-07 (code quality) | Both | Covered |

**All 19 requirements assigned. No gaps.**
