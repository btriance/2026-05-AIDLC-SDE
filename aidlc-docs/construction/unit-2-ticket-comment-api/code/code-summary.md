# Code Summary — UNIT-2: Ticket & Comment API

## Files Created

### Repository Layer
| File | Purpose | SD Elements |
|---|---|---|
| `app/repositories/ticket_repository.py` | TicketRepository: create, find_by_id, find_by_creator, find_all, update_status, update_assignee | T38 (ORM), T50 (UUID PKs), T2600/T2609 (pagination) |
| `app/repositories/comment_repository.py` | CommentRepository: create, find_by_ticket (SQL-level visibility filter), find_by_id | T2598 (SQL WHERE for is_internal), T38, T50 |

### Service Layer
| File | Purpose | SD Elements |
|---|---|---|
| `app/services/ticket_service.py` | TicketService: ownership kernel `_get_authorized_ticket()`, create/list/get/update_status/assign | T378 (object auth), T50 (404 not 403), T45 (logging) |
| `app/services/comment_service.py` | CommentService: add_comment (silent is_internal override), list_comments (delegates visibility to repo) | T2598 (include_internal), T378 (ownership delegation) |

### Routers
| File | Purpose | SD Elements |
|---|---|---|
| `app/routers/tickets.py` | 5 ticket endpoints; rate limits 30/min (mutations), 60/min (reads) | T1362 (rate limit), T184 (auth), T338 (RBAC), T403 (status codes), T2139 (response_model) |
| `app/routers/comments.py` | 2 comment endpoints; rate limits 30/min (POST), 60/min (GET) | T1362, T184, T2139 |

### Files Modified
| File | Change |
|---|---|
| `app/main.py` | Added `include_router()` for tickets and comments routers |
| `tests/conftest.py` | Added `another_employee_*` fixtures, `ticket_by_employee`, `ticket_id` fixtures |

### Tests
| File | PBT Properties | Coverage |
|---|---|---|
| `tests/unit/test_ticket_service.py` | PBT-U2-01, 02, 03, 06, 07, 09, 10 | Ticket visibility isolation, status update, assignment, pagination |
| `tests/unit/test_comment_service.py` | PBT-U2-04, 05, 08 | Internal visibility, public visibility, is_internal override |
| `tests/unit/test_visibility_invariants.py` | PBT-U2-11 | RuleBasedStateMachine: employee never sees internal, agent superset invariant |
| `tests/integration/test_ticket_routes.py` | — | 20 tests: create (6), list (4), get (5), status (4), assign (4) |
| `tests/integration/test_comment_routes.py` | — | 14 tests: add (9), list (5) |

---

## SD Elements Security CMs Implemented in UNIT-2

| CM | Title | Where Implemented |
|---|---|---|
| T378 (p8) | Object-level authorization | `ticket_service.py` (`_get_authorized_ticket`), `comment_service.py` |
| T2598 (p8) | Query-level access control (comment visibility) | `comment_repository.py` (SQL WHERE is_internal) |
| T50 (p8) | Indirect object references / 404 for ownership violations | `ticket_service.py` |
| T2600 (p7) | Control result set size | `ticket_repository.py`, `comment_repository.py` (offset/limit) |
| T2609 (p7) | Verify result set size | `routers/tickets.py` (`Query(le=100)`) |
| T1362 (p8) | API rate limiting | `routers/tickets.py`, `routers/comments.py` |
| T2139 (p7) | No API information exposure | All routes use explicit `response_model` |
| T403 (p8) | Proper HTTP status codes | 201 for creation, 200 for reads/mutations, 404/422/403/401 for errors |
| T45 (p5) | Log security events | `ticket_service.py` (access denied, mutations logged) |
| T184 (p9) | Auth checks on all REST services | All 7 new routes use `Depends(get_current_user)` |
| T338 (p7) | RBAC access control | `require_agent` on PATCH /status and PATCH /assign |
| T31 (p5) | Validate all input | Schemas (UNIT-1), pagination Query params |
| T34 (p5) | Reject malformed input | Schemas (UNIT-1) |

---

## PBT Properties Implemented (UNIT-2)

| ID | File | Description | Status |
|---|---|---|---|
| PBT-U2-01 | `test_ticket_service.py` | Created ticket in employee list | ✅ |
| PBT-U2-02 | `test_ticket_service.py` | Ticket not in other employee list | ✅ |
| PBT-U2-03 | `test_ticket_service.py` | Agent sees all tickets | ✅ |
| PBT-U2-04 | `test_comment_service.py` | Internal comment invisible to employee | ✅ |
| PBT-U2-05 | `test_comment_service.py` | Public comment visible to both roles | ✅ |
| PBT-U2-06 | `test_ticket_service.py` | Status update refreshes updated_at | ✅ |
| PBT-U2-07 | `test_ticket_service.py` | Assignment sets assignee_id | ✅ |
| PBT-U2-08 | `test_comment_service.py` | Employee is_internal forced False | ✅ |
| PBT-U2-09 | `test_ticket_service.py` | Cross-ticket employee access → 404 | ✅ |
| PBT-U2-10 | `test_ticket_service.py` | Pagination returns correct window | ✅ |
| PBT-U2-11 | `test_visibility_invariants.py` | Stateful RuleBasedStateMachine | ✅ |

---

## Complete API Surface (Post UNIT-1 + UNIT-2)

| Method | Path | Auth | Added In |
|---|---|---|---|
| GET | `/health` | None | UNIT-1 |
| POST | `/auth/register` | None | UNIT-1 |
| POST | `/auth/login` | None | UNIT-1 |
| GET | `/auth/me` | Bearer JWT | UNIT-1 |
| POST | `/tickets/` | Bearer JWT (employee only) | UNIT-2 |
| GET | `/tickets/` | Bearer JWT | UNIT-2 |
| GET | `/tickets/{id}` | Bearer JWT | UNIT-2 |
| PATCH | `/tickets/{id}/status` | Bearer JWT (agent only) | UNIT-2 |
| PATCH | `/tickets/{id}/assign` | Bearer JWT (agent only) | UNIT-2 |
| POST | `/tickets/{id}/comments` | Bearer JWT | UNIT-2 |
| GET | `/tickets/{id}/comments` | Bearer JWT | UNIT-2 |
