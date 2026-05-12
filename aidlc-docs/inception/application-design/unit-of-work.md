# Units of Work — Support Ticket API

## Decomposition Strategy

The Support Ticket API is a **single FastAPI monolith** decomposed into **2 sequential units of work** for implementation. Unit 1 provides the foundation that Unit 2 depends on. Both units share the same directory structure; decomposition is logical, not physical.

---

## Unit 1: Foundation

**ID**: UNIT-1
**Name**: Foundation — Auth, Data Layer & Project Scaffolding
**Type**: Module (within monolith)
**Status**: Pending

### Purpose
Establishes the entire project structure, all database models, the authentication system, and the core infrastructure that Unit 2 depends on. When Unit 1 is complete, the service is runnable with a working login endpoint, a seeded database, and all base infrastructure in place.

### Scope

| Category | Items |
|---|---|
| Project scaffolding | `app/main.py`, `app/config.py`, `app/database.py`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `requirements.txt` |
| ORM Models | `app/models/user.py`, `app/models/ticket.py`, `app/models/comment.py` (all 3 defined together for migration integrity) |
| Auth schemas | `app/schemas/auth.py` — LoginRequest, RegisterRequest, TokenResponse, TokenData |
| User repository | `app/repositories/user_repository.py` — UserRepository |
| Auth service | `app/services/auth_service.py` — AuthService (JWT, bcrypt) |
| Auth router | `app/routers/auth.py` — POST /auth/login, POST /auth/register |
| Auth dependencies | `app/dependencies/auth.py` — get_current_user, require_agent |
| Database migrations | `alembic/` environment, initial migration script |
| Seed data | `seed.py` — 2 users (1 employee, 1 agent), 3 tickets, 2 comments |

### Deliverables
- Running FastAPI app (`docker-compose up`)
- SQLite database with schema applied via Alembic
- POST /auth/login returning JWT
- POST /auth/register creating users
- JWT validation dependency ready for Unit 2 consumption
- Seeded database with sample data

### Dependencies
- None (Unit 1 is the foundation)

### Unit 1 Key Notes
- **All 3 ORM models** (User, Ticket, Comment) are defined in Unit 1 even though Ticket/Comment business logic is in Unit 2. This is necessary because Alembic generates migrations from the full model set, and defining models incrementally causes migration complexity.
- All models are defined once; Unit 2 only adds repository/service/router layers for Ticket and Comment.

---

## Unit 2: Ticket & Comment API

**ID**: UNIT-2
**Name**: Ticket & Comment API — Business Logic, Visibility Rules & Tests
**Type**: Module (within monolith)
**Status**: Pending (blocked by Unit 1)

### Purpose
Implements the core business functionality: full ticket lifecycle, comment system with visibility filtering, role-based access enforcement, rate limiting, and the complete test suite (example-based + Hypothesis property-based tests).

### Scope

| Category | Items |
|---|---|
| Ticket schemas | `app/schemas/ticket.py` — TicketCreate, TicketResponse, StatusUpdate |
| Comment schemas | `app/schemas/comment.py` — CommentCreate, CommentResponse |
| Ticket repository | `app/repositories/ticket_repository.py` — TicketRepository |
| Comment repository | `app/repositories/comment_repository.py` — CommentRepository |
| Ticket service | `app/services/ticket_service.py` — TicketService (ownership, visibility) |
| Comment service | `app/services/comment_service.py` — CommentService (internal note filtering) |
| Ticket router | `app/routers/tickets.py` — 5 endpoints with rate limiting |
| Comment router | `app/routers/comments.py` — 2 endpoints with rate limiting |
| Rate limiting | Per-route `@limiter.limit()` on all ticket/comment endpoints |
| Test suite | `tests/conftest.py`, `tests/example/`, `tests/property/` — full coverage |

### Deliverables
- All 9 API endpoints functional
- Role-based visibility enforced (employees see own tickets only; agents see all)
- Internal notes hidden from employees
- Rate limits active on all endpoints
- Example-based test suite (pytest)
- Hypothesis PBT suite with domain generators

### Dependencies
- **UNIT-1** must be complete: User model, Ticket/Comment models, auth dependency (`get_current_user`, `require_agent`), `get_db()`, `settings`, database engine

---

## Code Organization Strategy (Greenfield)

Both units share the **same monolith directory**. There is no physical separation between units — the decomposition is purely a development sequencing strategy.

```
app/                    <- Single shared application package
├── models/             <- Fully populated in Unit 1
├── schemas/            <- auth.py in Unit 1; ticket.py, comment.py in Unit 2
├── repositories/       <- user_repository.py in Unit 1; ticket/comment in Unit 2
├── services/           <- auth_service.py in Unit 1; ticket/comment in Unit 2
├── routers/            <- auth.py in Unit 1; tickets.py, comments.py in Unit 2
└── dependencies/       <- Fully populated in Unit 1
tests/                  <- Fully populated in Unit 2
```

---

## Summary

| Attribute | Unit 1: Foundation | Unit 2: Business API |
|---|---|---|
| **Primary concern** | Infrastructure + Auth | Business logic + Tests |
| **Models defined** | User, Ticket, Comment | (uses models from Unit 1) |
| **Endpoints** | POST /auth/login, POST /auth/register | 7 ticket/comment endpoints |
| **Blocked by** | Nothing | Unit 1 |
| **SD Elements survey** | Performed during NFR Requirements | Applies remaining CMs |
| **PBT scope** | Auth round-trips, token properties | Visibility invariants, status transitions |
