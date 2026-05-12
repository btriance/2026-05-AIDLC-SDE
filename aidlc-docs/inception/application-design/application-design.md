# Application Design — Support Ticket API

## Summary

A FastAPI monolith following a **layer-driven structure** with a **Repository pattern** and service orchestration layer. Authentication uses FastAPI dependency injection (`Depends()`). Rate limiting is applied per-route via `@limiter.limit()` decorators.

---

## Project Structure

```
app/
├── main.py                          # App factory, router registration, lifespan hooks
├── config.py                        # pydantic-settings: env var loading
├── database.py                      # SQLAlchemy engine, SessionLocal, get_db()
│
├── models/                          # SQLAlchemy ORM models (DB schema)
│   ├── __init__.py
│   ├── user.py                      # User: id, username, hashed_password, role, created_at
│   ├── ticket.py                    # Ticket: id, title, desc, severity, status, creator/assignee FK, timestamps
│   └── comment.py                   # Comment: id, ticket_id, author_id, body, is_internal, created_at
│
├── schemas/                         # Pydantic v2 request/response models
│   ├── __init__.py
│   ├── auth.py                      # LoginRequest, RegisterRequest, TokenResponse, TokenData
│   ├── ticket.py                    # TicketCreate, TicketResponse, StatusUpdate, AssignSelf
│   └── comment.py                   # CommentCreate, CommentResponse
│
├── repositories/                    # Database query encapsulation
│   ├── __init__.py
│   ├── user_repository.py           # UserRepository
│   ├── ticket_repository.py         # TicketRepository
│   └── comment_repository.py        # CommentRepository
│
├── services/                        # Business logic + orchestration
│   ├── __init__.py
│   ├── auth_service.py              # AuthService: auth, JWT, hashing
│   ├── ticket_service.py            # TicketService: lifecycle, role enforcement
│   └── comment_service.py          # CommentService: visibility filtering
│
├── routers/                         # FastAPI route handlers (thin layer)
│   ├── __init__.py
│   ├── auth.py                      # POST /auth/login, POST /auth/register
│   ├── tickets.py                   # GET/POST /tickets, PATCH status/assign
│   └── comments.py                  # GET/POST /tickets/{id}/comments
│
└── dependencies/                    # FastAPI DI functions
    ├── __init__.py
    └── auth.py                      # get_current_user, require_agent

alembic/                             # Migration environment
alembic.ini
seed.py                              # Bootstrap data script
Dockerfile
docker-compose.yml
.env.example
requirements.txt
tests/
├── conftest.py                      # Fixtures: test DB, test client, test users
├── example/                         # Example-based tests
│   ├── test_auth.py
│   ├── test_tickets.py
│   └── test_comments.py
└── property/                        # Hypothesis PBT tests
    ├── generators.py                # Domain generators (reusable)
    ├── test_auth_properties.py
    ├── test_ticket_properties.py
    └── test_comment_properties.py
```

---

## Components

See `components.md` for full component definitions and responsibilities.

### Quick Reference

| Component | File(s) | Responsibility |
|---|---|---|
| Models | `app/models/` | DB schema, ORM mappings |
| Schemas | `app/schemas/` | Request validation, response serialization |
| Repositories | `app/repositories/` | All DB queries (Repository pattern) |
| Services | `app/services/` | Business logic, role enforcement, visibility rules |
| Routers | `app/routers/` | HTTP endpoints, DI wiring, rate limiting |
| Dependencies | `app/dependencies/auth.py` | JWT auth, role guards |
| Database | `app/database.py` | Engine, session factory, `get_db()` |
| Config | `app/config.py` | Env-var settings via pydantic-settings |

---

## Method Signatures

See `component-methods.md` for all method signatures and their high-level purposes.

---

## Service Orchestration

See `services.md` for detailed orchestration flows for each service.

---

## Dependency Map

See `component-dependency.md` for the full dependency matrix and data flow diagrams.

---

## Architectural Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Project structure | Layer-driven | Simpler navigation for a small team; all models together, all routers together |
| DB access | Repository pattern | Testable, decoupled; services can be tested with mock repos |
| Auth enforcement | FastAPI `Depends()` | Idiomatic FastAPI; explicit per-route; easy to read and test |
| Rate limiting | Per-route `@limiter.limit()` | Allows different limits for sensitive vs read-only endpoints |
| Visibility enforcement | Service layer | Business rule stays in one place; no leakage to routes or repos |
| Ownership 404 vs 403 | 404 always | Prevents employee from discovering other users' ticket IDs |
| PBT framework | Hypothesis | Best Python PBT library; excellent shrinking; pytest integration |
| Security requirements | SD Elements | Replaces AIDLC security extension; countermeasures drive security design |

---

## API Endpoint Summary

| Method | Path | Auth | Role | Rate Limit |
|---|---|---|---|---|
| POST | /auth/login | None | Any | 10/minute |
| POST | /auth/register | None | Any | 5/minute |
| POST | /tickets | JWT | employee | 30/minute |
| GET | /tickets | JWT | any | 60/minute |
| GET | /tickets/{id} | JWT | any | 60/minute |
| PATCH | /tickets/{id}/status | JWT | support_agent | 60/minute |
| PATCH | /tickets/{id}/assign | JWT | support_agent | 60/minute |
| POST | /tickets/{id}/comments | JWT | any | 30/minute |
| GET | /tickets/{id}/comments | JWT | any | 60/minute |
