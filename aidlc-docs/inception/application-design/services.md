# Services — Support Ticket API

## Service Layer Design

The service layer sits between the router layer (HTTP boundary) and the repository layer (persistence boundary). Services own all business logic and orchestration. They are the only layer that enforces business rules such as role-based access, ownership checks, and visibility filtering.

---

## Service: AuthService

**File**: `app/services/auth_service.py`
**Responsibility**: All authentication-related logic — credential verification, JWT issuance, token validation, and password hashing.

### Orchestration Flow

```
Router: POST /auth/login
  └── AuthService.authenticate_user(db, username, password)
        ├── UserRepository.find_by_username(db, username)
        ├── verify_password(plain, hashed)
        └── Returns User or None
  └── AuthService.create_access_token(user)
        └── Returns signed JWT string
  └── Returns TokenResponse
```

```
Dependency: get_current_user(token)
  └── AuthService.verify_token(token)
        └── Returns TokenData(user_id, role) or raises 401
  └── UserRepository.find_by_id(db, token_data.user_id)
        └── Returns User or raises 401
```

### Key Interactions
- Depends on: `UserRepository`, `passlib` (bcrypt), `python-jose` (JWT)
- Called by: `auth.py` router, `auth.py` dependencies

---

## Service: TicketService

**File**: `app/services/ticket_service.py`
**Responsibility**: All ticket lifecycle management — creation, retrieval (with role filtering), status transitions, and assignment. Enforces ownership rules for employees.

### Orchestration Flow

```
Router: POST /tickets (employee)
  └── TicketService.create_ticket(db, data, current_user)
        └── TicketRepository.create(db, ...)
        └── Returns Ticket

Router: GET /tickets
  └── TicketService.list_tickets(db, current_user, skip, limit)
        ├── [employee] TicketRepository.find_by_creator(db, current_user.id, ...)
        └── [agent]    TicketRepository.find_all(db, ...)

Router: GET /tickets/{id}
  └── TicketService.get_ticket(db, ticket_id, current_user)
        ├── TicketRepository.find_by_id(db, ticket_id)  → 404 if None
        └── [employee] ownership check → 404 if not owner

Router: PATCH /tickets/{id}/status (agent only)
  └── TicketService.update_status(db, ticket_id, status, current_user)
        ├── TicketRepository.find_by_id(db, ticket_id)  → 404 if None
        └── TicketRepository.update_status(db, ticket, status)

Router: PATCH /tickets/{id}/assign (agent only)
  └── TicketService.assign_ticket(db, ticket_id, current_user)
        ├── TicketRepository.find_by_id(db, ticket_id)  → 404 if None
        └── TicketRepository.update_assignee(db, ticket, current_user.id)
```

### Key Interactions
- Depends on: `TicketRepository`
- Called by: `tickets.py` router
- Role guard for agent-only routes is applied at the router level via `Depends(require_agent)`

---

## Service: CommentService

**File**: `app/services/comment_service.py`
**Responsibility**: Comment creation with ownership and visibility enforcement. Filters internal notes for non-agent users.

### Orchestration Flow

```
Router: POST /tickets/{id}/comments
  └── CommentService.add_comment(db, ticket_id, data, current_user)
        ├── TicketRepository.find_by_id(db, ticket_id)  → 404 if None
        ├── [employee] ownership check → 404 if not owner
        ├── [employee] force is_internal = False
        └── CommentRepository.create(db, ticket_id, current_user.id, body, is_internal)

Router: GET /tickets/{id}/comments
  └── CommentService.list_comments(db, ticket_id, current_user)
        ├── TicketRepository.find_by_id(db, ticket_id)  → 404 if None
        ├── [employee] ownership check → 404 if not owner
        ├── include_internal = (current_user.role == support_agent)
        └── CommentRepository.find_by_ticket(db, ticket_id, include_internal)
```

### Key Interactions
- Depends on: `CommentRepository`, `TicketRepository` (for ownership + existence checks)
- Called by: `comments.py` router

---

## Service Dependency Summary

| Service | Repositories Used | Called By |
|---|---|---|
| AuthService | UserRepository | auth router, get_current_user dependency |
| TicketService | TicketRepository | tickets router |
| CommentService | CommentRepository, TicketRepository | comments router |

---

## Cross-Cutting: Role Enforcement Strategy

Role enforcement is split across two layers deliberately:

| Check | Enforced By | Mechanism |
|---|---|---|
| "Must be authenticated" | `get_current_user` dependency | 401 if JWT invalid |
| "Must be support_agent" | `require_agent` dependency | 403 if wrong role |
| "Must own this ticket" | Service layer | 404 (not 403, to avoid leaking existence) |
| "Internal notes hidden" | Service layer (CommentService) | `include_internal=False` for employees |

Using 404 (not 403) for ownership violations intentionally prevents employees from discovering tickets created by others.
