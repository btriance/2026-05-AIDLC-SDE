# NFR Requirements — UNIT-2: Ticket & Comment API

## Inherited Context

All tech stack decisions, infrastructure, security architecture, and base NFRs established in UNIT-1 apply to UNIT-2 without change. This document specifies only:

1. SD Elements CMs newly applicable to UNIT-2 ticket/comment implementation
2. Rate limiting specifications for ticket/comment endpoints
3. PBT extension requirements for UNIT-2 properties

**SD Elements Project**: Support Ticket API (ID: 452)  
**Security Source**: SD Elements exclusively (AIDLC security baseline disabled)

---

## Rate Limiting NFRs

### RATE-01: Ticket Endpoint Rate Limits

| Endpoint | Method | Rate Limit | Rationale |
|---|---|---|---|
| `POST /tickets` | Create | 30/minute per IP | Mutation; prevent spam ticket creation |
| `GET /tickets` | List | 60/minute per IP | Read; standard internal tool limit |
| `GET /tickets/{id}` | Detail | 60/minute per IP | Read; standard internal tool limit |
| `PATCH /tickets/{id}/status` | Status update | 30/minute per IP | Agent mutation; reasonable throughput |
| `PATCH /tickets/{id}/assign` | Assign | 30/minute per IP | Agent mutation; reasonable throughput |

### RATE-02: Comment Endpoint Rate Limits

| Endpoint | Method | Rate Limit | Rationale |
|---|---|---|---|
| `POST /tickets/{id}/comments` | Add comment | 30/minute per IP | Mutation; prevent comment spam |
| `GET /tickets/{id}/comments` | List comments | 60/minute per IP | Read; standard internal tool limit |

**Implementation**: `@limiter.limit("X/minute")` on each route function using the shared `limiter` instance from `app/limiter.py`  
**SD Elements ref**: T1362 (API rate limiting, priority 8)

---

## Security NFRs — SD Elements CMs (UNIT-2 Specific)

The following SD Elements CMs apply specifically to UNIT-2 code. CMs already implemented in UNIT-1 (auth, password hashing, JWT, etc.) are not repeated here.

### SEC-AUTHZ: Object-Level Authorization

#### SEC-AUTHZ-U2-01 (T378, Priority 8): Object-Level Authorization on Ticket Access
`TicketService.get_ticket()` verifies ticket ownership for employees before returning data. Agents bypass ownership check. Both cases handled in the same service method — ownership failure returns HTTP 404 (not 403).

This applies to all operations that take `ticket_id` as input: GET detail, PATCH status, PATCH assign, POST comment, GET comments.

**Layer**: `app/services/ticket_service.py`, `app/services/comment_service.py`

#### SEC-AUTHZ-U2-02 (T2598, Priority 8): Query-Level Access Control for Comments
`CommentRepository.find_by_ticket(include_internal: bool)` enforces comment visibility at the database query level via SQL WHERE clause. When `include_internal=False`, the WHERE clause `AND is_internal = false` is appended before the query executes.

Post-fetch application-layer filtering is NOT sufficient — SQL-level enforcement prevents any accidental leakage through pagination edge cases or future refactoring.

**Layer**: `app/repositories/comment_repository.py`

#### SEC-AUTHZ-U2-03 (T50, Priority 8): Indirect Object Reference Protection
All ticket and comment IDs are UUID4 (generated server-side in UNIT-1 models). UUIDs are unguessable. Ownership checks remain mandatory regardless of UUID opacity. Employees receive 404 for tickets they don't own — prevents confirmation that a ticket ID is valid.

**Layer**: `app/repositories/ticket_repository.py`, `app/repositories/comment_repository.py`

---

### SEC-INPUT: Input Validation for Ticket/Comment Schemas

#### SEC-INPUT-U2-01 (T31, Priority 5): Validate All Ticket/Comment Input
All ticket and comment fields validated via Pydantic schemas:
- `title`: `min_length=1`, `max_length=200`, stripped of whitespace
- `description`: `min_length=1`, `max_length=2000`, stripped of whitespace
- `severity`: strict `Severity` enum (422 on invalid)
- `status`: strict `TicketStatus` enum (422 on invalid)
- `body` (comment): `min_length=1`, `max_length=5000`, stripped of whitespace
- `is_internal`: boolean (default `False`)
- `skip`: `int`, min 0, default 0
- `limit`: `int`, min 1, max 100, default 100

**Layer**: `app/schemas/ticket.py`, `app/schemas/comment.py`

#### SEC-INPUT-U2-02 (T34, Priority 5): Reject Whitespace-Only Strings
Title, description, and comment body fields must be stripped of leading/trailing whitespace. After stripping, `min_length=1` is enforced. Pure-whitespace inputs return HTTP 422.

**Layer**: `app/schemas/ticket.py`, `app/schemas/comment.py` (Pydantic validators)

#### SEC-INPUT-U2-03 (T2600 + T2609, Priority 7): Control and Verify Result Set Size
List endpoints must enforce pagination:
- `skip`: default 0, minimum 0
- `limit`: default 100, maximum 100 (validated in schema; refuse values > 100)
- Repository methods apply `.offset(skip).limit(limit)` to ALL list queries

**Layer**: `app/schemas/ticket.py` (query params), `app/repositories/ticket_repository.py`, `app/repositories/comment_repository.py`

---

### SEC-API: API Response Security

#### SEC-API-U2-01 (T2139, Priority 7): No Internal Data Exposure in Responses
All ticket and comment endpoints use explicit `response_model` on the router. Never return raw ORM objects:
- `TicketResponse`: exposes id, title, description, severity, status, creator_id, assignee_id, created_at, updated_at
- `CommentResponse`: exposes id, ticket_id, author_id, body, is_internal, created_at
- `is_internal` field in `CommentResponse` is visible but harmless — employees never receive comments where `is_internal=True`

**Layer**: `app/schemas/ticket.py`, `app/schemas/comment.py`, `app/routers/tickets.py`, `app/routers/comments.py`

#### SEC-API-U2-02 (T403, Priority 8): Proper HTTP Status Codes
- `POST /tickets` (success): HTTP 201 Created
- `GET /tickets`, `GET /tickets/{id}`: HTTP 200 OK
- `PATCH /tickets/{id}/status`, `PATCH /tickets/{id}/assign`: HTTP 200 OK
- `POST /tickets/{id}/comments` (success): HTTP 201 Created
- `GET /tickets/{id}/comments`: HTTP 200 OK
- Resource not found: HTTP 404
- Invalid input: HTTP 422
- Rate limit exceeded: HTTP 429

**Layer**: `app/routers/tickets.py`, `app/routers/comments.py`

---

### SEC-LOGGING: Logging for Ticket/Comment Operations

#### SEC-LOG-U2-01 (T45, Priority 5): Log Authorization Events
Log the following at INFO or WARNING level in ticket/comment services:
- Authorization failure: user ID, ticket ID, endpoint (as WARNING)
- Ticket creation: user ID, ticket ID (as INFO)
- Status update: agent ID, ticket ID, old status → new status (as INFO)
- Assignment: agent ID, ticket ID (as INFO)

Do NOT log full ticket title/description/comment body in security logs (PII-adjacent content).

**Layer**: `app/services/ticket_service.py`, `app/services/comment_service.py`

---

## Performance NFRs (UNIT-2 Additions)

### PERF-U2-01: Ticket/Comment Endpoint Response Times
- `GET /tickets` (list): p99 < 100ms (paginated, indexed by creator_id)
- `GET /tickets/{id}` (detail): p99 < 100ms (single PK lookup)
- `PATCH` mutations: p99 < 150ms (single PK lookup + update)
- `POST` creations: p99 < 150ms (single INSERT)

Pagination defaults (limit=100) are acceptable for internal tool with expected < 100 concurrent users.

### PERF-U2-02: Database Index Requirements
The ticket and comment tables benefit from the following indexes (already covered by FK constraints in SQLAlchemy but explicitly noted):
- `tickets.creator_id` — used by employee `find_by_creator()` queries
- `comments.ticket_id` — used by `find_by_ticket()` queries
- `comments.is_internal` — considered for coverage on visibility filter; low cardinality so not required

SQLAlchemy FK columns are indexed automatically via the ORM `ForeignKey` constraint.

---

## Reliability NFRs (UNIT-2 Additions)

### REL-U2-01: Atomic Ticket Mutations
`TicketRepository.update_status()` and `update_assignee()` must be atomic:
- Set both the business field AND `updated_at` in the same `db.commit()`
- If the commit fails (e.g., database locked), no partial update is persisted
- Service-level rollback handled by `get_db()` session lifecycle (UNIT-1 pattern, inherited)

---

## Maintainability NFRs (UNIT-2)

### MAINT-U2-01: Property-Based Testing — PBT-U2-01 through PBT-U2-11
All 11 UNIT-2 PBT properties identified in business-rules.md must be implemented:

| Property | Test File | Strategy |
|---|---|---|
| PBT-U2-01 | `tests/unit/test_ticket_service.py` | `st.from_regex(r'[a-zA-Z][a-zA-Z0-9]{3,19}')` for username |
| PBT-U2-02 | `tests/unit/test_ticket_service.py` | Two distinct employee users |
| PBT-U2-03 | `tests/unit/test_ticket_service.py` | `st.lists(...)` of employees |
| PBT-U2-04 | `tests/unit/test_comment_service.py` | `st.text(min_size=1, max_size=100)` for body |
| PBT-U2-05 | `tests/unit/test_comment_service.py` | `st.text(min_size=1, max_size=100)` for body |
| PBT-U2-06 | `tests/unit/test_ticket_service.py` | `st.sampled_from(TicketStatus)` |
| PBT-U2-07 | `tests/unit/test_ticket_service.py` | Fixed strategy; max_examples=20 |
| PBT-U2-08 | `tests/unit/test_comment_service.py` | `st.booleans()` |
| PBT-U2-09 | `tests/unit/test_ticket_service.py` | Two distinct employees |
| PBT-U2-10 | `tests/unit/test_ticket_service.py` | `st.integers(0,5)`, `st.integers(1,3)` |
| PBT-U2-11 | `tests/unit/test_visibility_invariants.py` | `RuleBasedStateMachine` |

**PBT Extension Compliance Status**: PBT-01 compliant — all 11 properties identified, documented with strategies ✅

---

## SD Elements CM Coverage — UNIT-2

| CM | Title | Where Addressed |
|---|---|---|
| T378 (p8) | Object-level authorization | `ticket_service.py`, `comment_service.py` |
| T2598 (p8) | Query-level access control | `comment_repository.py` |
| T50 (p8) | Indirect object references (UUID) | Models (UNIT-1), access check pattern (UNIT-2) |
| T31 (p5) | Validate all input | `schemas/ticket.py`, `schemas/comment.py` |
| T34 (p5) | Reject malformed input | `schemas/ticket.py`, `schemas/comment.py` |
| T2600 (p7) | Control result set size | `repositories/*.py` (pagination) |
| T2609 (p7) | Verify result set size | `repositories/*.py` (limit enforcement) |
| T1362 (p8) | API rate limiting | `routers/tickets.py`, `routers/comments.py` |
| T2139 (p7) | No API information exposure | `schemas/*.py`, `routers/*.py` |
| T403 (p8) | Proper HTTP status codes | `routers/tickets.py`, `routers/comments.py` |
| T45 (p5) | Log security events | `services/ticket_service.py`, `services/comment_service.py` |
