# Business Logic Model — UNIT-2: Ticket & Comment API

## Overview

UNIT-2 implements two business domains: **Ticket Management** and **Comment Management**. Each domain has a repository layer (data access) and a service layer (business logic + authorization). All business rules are enforced in the service layer; repositories are intentionally "dumb" — they execute queries without any role logic.

---

## TicketRepository — Data Access Logic

### `create(db, title, description, severity, creator_id) → Ticket`
1. Instantiate `Ticket(id=uuid4(), title=title, description=description, severity=severity, status=TicketStatus.open, creator_id=creator_id, assignee_id=None, created_at=now, updated_at=now)`
2. `db.add(ticket)`, `db.commit()`, `db.refresh(ticket)`
3. Return ticket

### `find_by_id(db, ticket_id) → Optional[Ticket]`
1. `db.query(Ticket).filter(Ticket.id == ticket_id).first()`
2. Return result or None

### `find_by_creator(db, creator_id, skip, limit) → List[Ticket]`
1. `db.query(Ticket).filter(Ticket.creator_id == creator_id).offset(skip).limit(limit).all()`
2. Return list (may be empty)

### `find_all(db, skip, limit) → List[Ticket]`
1. `db.query(Ticket).offset(skip).limit(limit).all()`
2. Return list (may be empty)

### `update_status(db, ticket, status) → Ticket`
1. `ticket.status = status`
2. `ticket.updated_at = datetime.utcnow()`
3. `db.commit()`, `db.refresh(ticket)`
4. Return ticket

### `update_assignee(db, ticket, assignee_id) → Ticket`
1. `ticket.assignee_id = assignee_id`
2. `ticket.updated_at = datetime.utcnow()`
3. `db.commit()`, `db.refresh(ticket)`
4. Return ticket

---

## CommentRepository — Data Access Logic

### `create(db, ticket_id, author_id, body, is_internal) → Comment`
1. Instantiate `Comment(id=uuid4(), ticket_id=ticket_id, author_id=author_id, body=body, is_internal=is_internal, created_at=now)`
2. `db.add(comment)`, `db.commit()`, `db.refresh(comment)`
3. Return comment

### `find_by_ticket(db, ticket_id, include_internal) → List[Comment]`
1. Start query: `db.query(Comment).filter(Comment.ticket_id == ticket_id)`
2. **If `include_internal=False`**: append `.filter(Comment.is_internal == False)`
3. `.all()`
4. Return list

*This is the visibility enforcement point — the filter is applied at SQL level, not post-fetch.*

### `find_by_id(db, comment_id) → Optional[Comment]`
1. `db.query(Comment).filter(Comment.id == comment_id).first()`
2. Return result or None

---

## TicketService — Business Logic

### `create_ticket(db, data: TicketCreate, current_user: User) → Ticket`
```
Preconditions:
  - current_user.role == employee (enforced at router; service trusts the dependency)

Logic:
  1. Delegate to ticket_repository.create(db, data.title, data.description, data.severity, current_user.id)
  2. Return created Ticket

Postconditions:
  - New ticket in DB with status=open, assignee=None, creator=current_user.id
```

### `list_tickets(db, current_user: User, skip: int, limit: int) → List[Ticket]`
```
Logic:
  If current_user.role == employee:
    → ticket_repository.find_by_creator(db, current_user.id, skip, limit)
  Else (support_agent):
    → ticket_repository.find_all(db, skip, limit)
  Return list
```

### `get_ticket(db, ticket_id: UUID, current_user: User) → Ticket`
```
Logic:
  1. ticket = ticket_repository.find_by_id(db, ticket_id)
  2. If ticket is None: raise HTTP 404 "Ticket not found"
  3. If current_user.role == employee AND ticket.creator_id != current_user.id:
       raise HTTP 404 "Ticket not found"  ← same message; no information leakage
  4. Return ticket
```

### `update_status(db, ticket_id: UUID, status: TicketStatus, current_user: User) → Ticket`
```
Preconditions:
  - current_user.role == support_agent (enforced by require_agent at router level)

Logic:
  1. ticket = get_ticket(db, ticket_id, current_user)  ← reuse access check
  2. ticket_repository.update_status(db, ticket, status)
  3. Return updated ticket
```

### `assign_ticket(db, ticket_id: UUID, current_user: User) → Ticket`
```
Preconditions:
  - current_user.role == support_agent (enforced by require_agent at router level)

Logic:
  1. ticket = get_ticket(db, ticket_id, current_user)  ← agents always pass ownership check
  2. ticket_repository.update_assignee(db, ticket, current_user.id)
  3. Return updated ticket
```

---

## CommentService — Business Logic

### `add_comment(db, ticket_id: UUID, data: CommentCreate, current_user: User) → Comment`
```
Logic:
  1. ticket = ticket_repository.find_by_id(db, ticket_id)
  2. If ticket is None: raise HTTP 404 "Ticket not found"
  3. If current_user.role == employee AND ticket.creator_id != current_user.id:
       raise HTTP 404 "Ticket not found"
  4. Determine is_internal:
       If current_user.role == employee: is_internal = False  ← forced override
       Else: is_internal = data.is_internal
  5. comment_repository.create(db, ticket_id, current_user.id, data.body, is_internal)
  6. Return created comment
```

### `list_comments(db, ticket_id: UUID, current_user: User) → List[Comment]`
```
Logic:
  1. ticket = ticket_repository.find_by_id(db, ticket_id)
  2. If ticket is None: raise HTTP 404 "Ticket not found"
  3. If current_user.role == employee AND ticket.creator_id != current_user.id:
       raise HTTP 404 "Ticket not found"
  4. include_internal = (current_user.role == support_agent)
  5. comment_repository.find_by_ticket(db, ticket_id, include_internal)
  6. Return list
```

---

## Router Layer

### `app/routers/tickets.py`

| Route | Method | Auth Dependency | Rate Limit | Service Call |
|---|---|---|---|---|
| `POST /tickets` | create | `get_current_user` | 30/min | `ticket_service.create_ticket()` |
| `GET /tickets` | list | `get_current_user` | 60/min | `ticket_service.list_tickets()` |
| `GET /tickets/{ticket_id}` | detail | `get_current_user` | 60/min | `ticket_service.get_ticket()` |
| `PATCH /tickets/{ticket_id}/status` | update_status | `require_agent` | 30/min | `ticket_service.update_status()` |
| `PATCH /tickets/{ticket_id}/assign` | assign | `require_agent` | 30/min | `ticket_service.assign_ticket()` |

**Note on BR-TICKET-03**: `POST /tickets` uses `get_current_user` (not `require_agent`). The spec says employees create tickets, but the application design does not define a `require_employee` dependency — creation is open to any authenticated user. A check in the service layer can enforce employee-only creation if desired. Given the spec says "Authenticated employees MUST be able to create a ticket" and is silent on whether agents can, the service will accept any authenticated user for ticket creation. This is a deliberate permissive choice — agents triaging for employees should not be blocked.

**Updated**: After review of the spec (FR-04), creation is restricted to employees only. The `TicketService.create_ticket()` SHOULD add a role check. Since there's no `require_employee` dependency in UNIT-1, a simple check in `TicketService.create_ticket()` will raise HTTP 403 if the caller is an agent. This is consistent with the spec intent.

### `app/routers/comments.py`

| Route | Method | Auth Dependency | Rate Limit | Service Call |
|---|---|---|---|---|
| `POST /tickets/{ticket_id}/comments` | add_comment | `get_current_user` | 30/min | `comment_service.add_comment()` |
| `GET /tickets/{ticket_id}/comments` | list_comments | `get_current_user` | 60/min | `comment_service.list_comments()` |

---

## PBT Property Specifications

### PBT-U2-01: Ticket Created by Employee in Their List
```python
@given(st.from_regex(r'[a-zA-Z][a-zA-Z0-9]{3,19}', fullmatch=True))
def test_created_ticket_in_employee_list(username):
    # Create employee, create ticket, list tickets
    # Property: ticket.id in [t.id for t in list_result]
```

### PBT-U2-02: Ticket Not in Other Employee's List
```python
@given(two_distinct_usernames)
def test_ticket_not_in_other_employee_list(u1, u2):
    # Create ticket as employee u1, list as employee u2
    # Property: ticket not in u2's list
```

### PBT-U2-03: Agent Sees All Tickets
```python
@given(st.lists(employee_username_strategy, min_size=1, max_size=5))
def test_agent_sees_all_tickets(employees):
    # Each employee creates 1 ticket, agent lists all
    # Property: count(agent_list) == count(all_created)
```

### PBT-U2-04: Internal Comment Never Visible to Employee
```python
@given(valid_comment_body)
def test_internal_comment_invisible_to_employee(body):
    # Agent adds is_internal=True comment
    # Employee lists comments on their ticket
    # Property: no comment in employee list has is_internal=True
```

### PBT-U2-05: User-Visible Comment Visible to Both Roles
```python
@given(valid_comment_body)
def test_user_visible_comment_returned_to_both(body):
    # Employee adds comment (always is_internal=False)
    # Both employee and agent list comments
    # Property: comment appears in both lists
```

### PBT-U2-06: Status Update Refreshes updated_at
```python
@given(st.sampled_from(["open", "in_progress", "resolved", "closed"]))
def test_status_update_refreshes_timestamp(new_status):
    # Record original updated_at, update status
    # Property: new updated_at >= original updated_at, status == new_status
```

### PBT-U2-07: Assignment Sets Assignee to Acting Agent
```python
@settings(max_examples=20)
def test_assignment_sets_assignee_id():
    # Agent assigns ticket, fetch ticket
    # Property: ticket.assignee_id == agent.id
```

### PBT-U2-08: Employee is_internal Override
```python
@given(st.booleans())
def test_employee_comment_always_not_internal(submitted_value):
    # Employee creates comment with is_internal=submitted_value
    # Property: stored comment.is_internal == False
```

### PBT-U2-09: Employee Access Control Returns 404
```python
@given(two_distinct_employee_usernames)
def test_employee_other_ticket_returns_404(e1, e2):
    # Create ticket as e1, attempt GET as e2
    # Property: response status == 404
```

### PBT-U2-10: Pagination Correctness
```python
@given(st.integers(min_value=0, max_value=5), st.integers(min_value=1, max_value=3))
def test_pagination_returns_correct_window(skip, limit):
    # Create N tickets, page through all with skip/limit
    # Property: no duplicates, union of all pages == all tickets
```

### PBT-U2-11: Stateful Visibility Invariant (RuleBasedStateMachine)
```python
# States: empty, has_tickets, has_comments
# Rules: create_ticket, add_public_comment, add_internal_comment, list_as_employee, list_as_agent
# Invariant: agent comment list always >= employee comment list (superset)
# Invariant: internal comment count is always 0 in employee view
```
