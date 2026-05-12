# Component Dependency Map — Support Ticket API

## Dependency Matrix

| Consumer | Depends On | Type |
|---|---|---|
| `routers/auth.py` | `AuthService`, `UserRepository` (via service), `schemas/auth.py` | Direct |
| `routers/tickets.py` | `TicketService`, `schemas/ticket.py`, `dependencies/auth.py` | Direct |
| `routers/comments.py` | `CommentService`, `schemas/comment.py`, `dependencies/auth.py` | Direct |
| `services/auth_service.py` | `UserRepository`, `models/user.py`, `config.py` | Direct |
| `services/ticket_service.py` | `TicketRepository`, `models/ticket.py` | Direct |
| `services/comment_service.py` | `CommentRepository`, `TicketRepository`, `models/comment.py` | Direct |
| `repositories/user_repository.py` | `models/user.py`, `database.py` | Direct |
| `repositories/ticket_repository.py` | `models/ticket.py`, `database.py` | Direct |
| `repositories/comment_repository.py` | `models/comment.py`, `database.py` | Direct |
| `dependencies/auth.py` | `AuthService`, `UserRepository` (via service), `database.py` | Direct |
| `main.py` | All routers, `database.py`, `config.py` | Orchestration |

---

## Data Flow — Request Lifecycle

```
HTTP Request
     |
     v
[FastAPI Router]
  - Validates Pydantic schema (request body/params)
  - Executes Depends() chain: get_db → get_current_user → require_agent (if needed)
  - Applies @limiter.limit() rate check
     |
     v
[Service Layer]
  - Enforces business rules (ownership, role, visibility)
  - Orchestrates repository calls
  - Raises HTTPException on rule violations
     |
     v
[Repository Layer]
  - Executes SQLAlchemy queries against SQLite
  - Returns ORM model instances
     |
     v
[Service Layer] (returns result to router)
     |
     v
[FastAPI Router]
  - Serializes ORM model → Pydantic response schema
  - Returns HTTP response
```

---

## Authentication Flow

```
Every Protected Request
     |
     v
Bearer JWT in Authorization header
     |
     v
[dependencies/auth.py: get_current_user]
  └── AuthService.verify_token(token)      # Decode + validate JWT
  └── UserRepository.find_by_id(user_id)   # Load User from DB
  └── Returns User object (injected via Depends)
     |
     v
[dependencies/auth.py: require_agent] (agent-only routes)
  └── Checks User.role == support_agent    # 403 if not agent
     |
     v
[Route Handler] receives current_user: User
```

---

## Layer Boundaries (No Skipping Allowed)

```
Routers  ──calls──>  Services  ──calls──>  Repositories  ──queries──>  SQLite DB
                        |
                    (raises HTTPException)
                        |
                     FastAPI
                    (converts to HTTP error response)
```

**Rule**: Routers MUST NOT call repositories directly. Services MUST NOT depend on other services. Repositories MUST NOT contain business logic.

---

## External Dependencies

| Library | Used By | Purpose |
|---|---|---|
| `fastapi` | Routers, main.py | HTTP framework |
| `sqlalchemy` | Models, Repositories, database.py | ORM + query builder |
| `alembic` | alembic/ | Schema migrations |
| `pydantic[email]` | Schemas, config.py | Request validation, settings |
| `pydantic-settings` | config.py | Env var loading |
| `python-jose[cryptography]` | AuthService | JWT sign/verify |
| `passlib[bcrypt]` | AuthService | Password hashing |
| `slowapi` | Routers, main.py | Rate limiting |
| `hypothesis` | tests/ | Property-based testing |
| `pytest` | tests/ | Test runner |
| `httpx` | tests/ | Async test client for FastAPI |
| `uvicorn` | Dockerfile, docker-compose | ASGI server |
