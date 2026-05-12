# NFR Design Patterns — UNIT-2: Ticket & Comment API

## Overview

UNIT-2 inherits all 11 patterns established in UNIT-1. This document describes:
1. Which UNIT-1 patterns apply to UNIT-2 components without modification
2. Three new patterns specific to UNIT-2 business logic

---

## Inherited Patterns (from UNIT-1 — Applied Unchanged)

| Pattern | Applied In UNIT-2 | Key files |
|---|---|---|
| Pattern 1: JWT Auth Chain | All ticket/comment routes use `Depends(get_current_user)` | `routers/tickets.py`, `routers/comments.py` |
| Pattern 4: Request Input Validation | Ticket/comment schemas use same Pydantic validator structure | `schemas/ticket.py`, `schemas/comment.py` |
| Pattern 5: Authorization Enforcement | Ticket/comment services enforce object-level auth | `services/ticket_service.py`, `services/comment_service.py` |
| Pattern 6: Rate Limiting | All 7 new endpoints use `@limiter.limit()` from shared `app/limiter.py` | `routers/tickets.py`, `routers/comments.py` |
| Pattern 9: Error Handling | Same `HTTPException(404/403/422)` raises in services | `services/ticket_service.py`, `services/comment_service.py` |
| Pattern 10: Security Logging | Services log authorization failures and mutations | `services/ticket_service.py`, `services/comment_service.py` |
| Pattern 11: Response Schema Filtering | All routes declare explicit `response_model` | `routers/tickets.py`, `routers/comments.py` |

---

## Pattern 12: Ticket Ownership Isolation

**Satisfies**: SEC-AUTHZ-U2-01, SEC-AUTHZ-U2-03  
**SD Elements**: T378 (p8), T50 (p8)  
**Business Rules**: BR-TICKET-01, BR-ERROR-01

### Design

A single reusable authorization kernel in `TicketService` that is called by every operation touching a specific ticket. All other service methods delegate to it — they never call `TicketRepository.find_by_id()` directly.

```
TicketService._get_authorized_ticket(db, ticket_id, current_user) → Ticket:
    ┌──────────────────────────────────────────────────────────────┐
    │ 1. ticket = TicketRepository.find_by_id(db, ticket_id)       │
    │    If None → raise HTTP 404 "Ticket not found"               │
    │                                                              │
    │ 2. If current_user.role == employee:                         │
    │      If ticket.creator_id != current_user.id:               │
    │        raise HTTP 404 "Ticket not found"  ← NOT 403         │
    │      (same message for missing and unauthorized)             │
    │                                                              │
    │ 3. Return ticket                                             │
    └──────────────────────────────────────────────────────────────┘
```

**Why 404 and not 403?**  
Returning 403 for an unauthorized ticket would confirm that the ticket ID exists — allowing employees to enumerate valid ticket IDs by probing with random UUIDs. Returning 404 for both "not found" and "unauthorized" reveals nothing about whether the ticket exists (T50, SEC-AUTHZ-U2-03).

**Callers** (all delegate here):
- `TicketService.get_ticket()`
- `TicketService.update_status()`
- `TicketService.assign_ticket()`
- `CommentService.add_comment()`
- `CommentService.list_comments()`

**Agents bypass ownership check**: The role check (`current_user.role == employee`) means agents always proceed past step 2. They can still receive 404 if the ticket genuinely does not exist (step 1).

---

## Pattern 13: SQL-Level Comment Visibility

**Satisfies**: SEC-AUTHZ-U2-02, BR-COMMENT-05  
**SD Elements**: T2598 (p8)  
**Business Rules**: BR-COMMENT-01, BR-COMMENT-02

### Design

Comment visibility is enforced by a query parameter that flows from role to SQL WHERE clause. The chain never allows application-layer filtering — the query is already filtered before any Python code touches the result set.

```
Request → CommentService.list_comments(db, ticket_id, current_user)
                │
                ▼
    include_internal = (current_user.role == support_agent)
                │                    │
                │ True (agent)        │ False (employee)
                ▼                    ▼
    CommentRepository.find_by_ticket(db, ticket_id, include_internal)
                │
                ▼
    query = db.query(Comment).filter(Comment.ticket_id == ticket_id)
    if not include_internal:
        query = query.filter(Comment.is_internal == False)  ← SQL WHERE
    return query.order_by(Comment.created_at).all()
```

**Why SQL-level?**  
If visibility were enforced at the application layer (fetch all, then filter in Python), a pagination edge case could occur: requesting `limit=5` might return 3 user-visible + 2 internal comments, and after Python filtering only 3 are returned — but the client doesn't know 5 were fetched. SQL-level filtering ensures `limit` applies to the already-filtered result set, making pagination predictable and secure.

### is_internal Override for Employees

```
CommentService.add_comment(db, ticket_id, data: CommentCreate, current_user)
                │
                ▼
    is_internal = data.is_internal if current_user.role == support_agent
                  else False          ← override regardless of submitted value
                │
                ▼
    CommentRepository.create(db, ticket_id, current_user.id, data.body, is_internal)
```

No error is raised. The override is silent — clients receive a 201 Created with `is_internal=False` in the response, which is the stored truth.

---

## Pattern 14: Pagination Guard

**Satisfies**: SCALE-02, SEC-INPUT-U2-03  
**SD Elements**: T2600 (p7), T2609 (p7)  
**Business Rules**: BR-VALID-06

### Design

`skip` and `limit` are declared as typed FastAPI `Query` parameters with explicit bounds on every list endpoint. Pydantic enforces the bounds before the route handler is called.

```python
async def list_tickets(
    skip: int = Query(default=0, ge=0, description="Number of records to skip"),
    limit: int = Query(default=100, ge=1, le=100, description="Max records to return"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
```

- `skip < 0` → HTTP 422 (Pydantic/FastAPI automatic)
- `limit < 1` → HTTP 422
- `limit > 100` → HTTP 422
- `limit = 0` is invalid (ge=1) — prevents accidental empty-response pagination

The repository receives validated `skip` and `limit` and applies them directly:
```python
.offset(skip).limit(limit).all()
```

This pattern is consistent between `find_by_creator`, `find_all`, and `find_by_ticket` — all list queries paginate identically.

---

## Pattern Summary — UNIT-2

| Pattern | Primary Files | Key SD Elements |
|---|---|---|
| Pattern 12: Ownership Isolation | `services/ticket_service.py`, `services/comment_service.py` | T378, T50 |
| Pattern 13: SQL Visibility | `repositories/comment_repository.py`, `services/comment_service.py` | T2598 |
| Pattern 14: Pagination Guard | `routers/tickets.py`, `routers/comments.py`, `repositories/*.py` | T2600, T2609 |

Plus inherited from UNIT-1: Patterns 1, 4, 5, 6, 9, 10, 11.
