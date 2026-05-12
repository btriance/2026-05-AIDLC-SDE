# Code Summary — UNIT-1: Foundation

## Files Created

### Configuration & Infrastructure
| File | Purpose |
|---|---|
| `app/__init__.py` | Package init |
| `app/core/__init__.py` | Package init |
| `app/core/config.py` | Settings via pydantic-settings; `jwt_secret_key` has no default (T76) |
| `app/database.py` | SQLAlchemy engine with FK + WAL pragmas; `get_db()` session generator |
| `app/limiter.py` | Shared slowapi `Limiter` instance (avoid circular imports) |

### ORM Models
| File | Purpose | SD Elements |
|---|---|---|
| `app/models/__init__.py` | Exports all models for Alembic | — |
| `app/models/user.py` | `User` + `UserRole` enum | T151 (uuid4 CSPRNG) |
| `app/models/ticket.py` | `Ticket` + `Severity` + `TicketStatus` enums | T50 (UUID indirect refs) |
| `app/models/comment.py` | `Comment` with `is_internal` visibility flag | T2598 (query-level access) |

### Pydantic Schemas
| File | Purpose | SD Elements |
|---|---|---|
| `app/schemas/token.py` | `TokenData`, `TokenResponse` | T1919 (JWT) |
| `app/schemas/user.py` | `UserCreate` (password validator), `UserResponse` (no hash field) | T5, T2139 |
| `app/schemas/ticket.py` | `TicketCreate/Response`, status/assign updates | T31, T34 |
| `app/schemas/comment.py` | `CommentCreate/Response` | T31, T34 |

### Repository Layer
| File | Purpose | SD Elements |
|---|---|---|
| `app/repositories/user_repository.py` | `find_by_username`, `find_by_id`, `create` | T38 (ORM parameterized SQL) |

### Service Layer
| File | Purpose | SD Elements |
|---|---|---|
| `app/services/auth_service.py` | bcrypt hashing, JWT create/verify, `DUMMY_HASH` timing defense | T1919, T7, T59, T73 |

### Dependencies
| File | Purpose | SD Elements |
|---|---|---|
| `app/dependencies/auth.py` | `get_current_user` (live DB check), `require_agent` (role guard) | T184, T338, T378 |

### Routers
| File | Purpose | SD Elements |
|---|---|---|
| `app/routers/auth.py` | `POST /auth/register` (5/min), `POST /auth/login` (10/min), `GET /auth/me` | T1362, T517, T8 |

### Application
| File | Purpose | SD Elements |
|---|---|---|
| `app/main.py` | FastAPI app, slowapi middleware, size check, generic 500 handler, `/health` | T159, T403, T1873 |

### Migrations & Seed
| File | Purpose |
|---|---|
| `alembic.ini` | Alembic config (reads DATABASE_URL from env) |
| `alembic/env.py` | Migration env; imports all models for autogenerate |
| `alembic/script.py.mako` | Migration template |
| `alembic/versions/001_initial_schema.py` | Creates `users`, `tickets`, `comments` tables |
| `scripts/seed.py` | Seeds 2 users, 3 tickets, 2 comments; idempotent; passwords from env vars |

### Tests
| File | PBT Properties | Coverage |
|---|---|---|
| `tests/conftest.py` | — | In-memory DB, TestClient, auth fixtures |
| `tests/unit/test_auth_service.py` | PBT-U1-01 to PBT-U1-08 | hash round-trip, hash≠plain, wrong-pw fails, salt uniqueness, JWT round-trips, expired/tampered rejection |
| `tests/unit/test_user_repository.py` | PBT-U1-09 to PBT-U1-11 | DB round-trip, uniqueness enforcement, stateful machine |
| `tests/integration/test_auth_routes.py` | — | register/login/me endpoints, RBAC, anti-enumeration |

### Deployment
| File | Purpose | SD Elements |
|---|---|---|
| `Dockerfile` | Non-root `appuser` (uid 1000), no secrets in layers | T1174, T1186, T4751 |
| `docker-compose.yml` | `migrate` + `api` services, `cap_drop: ALL`, loopback port binding | T1191, T1196, T1207 |
| `.env.example` | Template with no real secrets | T76 |
| `.gitignore` | Excludes `.env`, `data/`, `*.db` | T76 |
| `requirements.txt` | Pinned dependencies | T186 |
| `requirements-dev.txt` | Dev/test dependencies | T186 |

---

## SD Elements Security CMs Implemented in UNIT-1

| CM | Title | Where Implemented |
|---|---|---|
| T1919 (p9) | Use JWT securely (HS256) | `auth_service.py` |
| T7 (p6) | Salt and hash passwords (bcrypt ≥12) | `auth_service.py` |
| T5 (p5) | Password minimum standards (NIST 8 chars) | `schemas/user.py` |
| T38 (p10) | Bind variables in SQL (ORM) | `repositories/user_repository.py` |
| T76 (p10) | No hardcoded passwords | `core/config.py` |
| T31 (p5) | Validate all input | `schemas/*.py` |
| T34 (p5) | Reject malformed input (strip + min_length) | `schemas/ticket.py`, `schemas/comment.py` |
| T184 (p9) | Auth checks on REST services | `dependencies/auth.py`, all routers |
| T378 (p8) | Authorize every data object request | `dependencies/auth.py` |
| T338 (p7) | RBAC access control | `dependencies/auth.py` |
| T517 (p6) + T8 (p5) | Anti-enumeration + consistent error messages | `routers/auth.py`, `services/auth_service.py` |
| T73 (p5) | Random delays on auth failure (DUMMY_HASH) | `services/auth_service.py` |
| T1362 (p8) | API rate limiting | `routers/auth.py` (slowapi) |
| T151 (p7) | Cryptographically secure random numbers | ORM models (uuid4) |
| T59 (p8) | Standard crypto libraries | `auth_service.py` (passlib, python-jose) |
| T2139 (p7) | No API information exposure | `schemas/user.py` (no hashed_password field) |
| T159 (p5) | Secure error handling | `main.py` (generic 500 handler) |
| T1873 (p5) | No server header | Dockerfile CMD (`--no-server-header`) |
| T1174 (p9) | Non-root container user | Dockerfile |
| T1191 (p8) | Drop Linux capabilities | `docker-compose.yml` |
| T1196 (p8) | Open only needed ports | `docker-compose.yml` (loopback bind) |
| T1186 (p10) | No secrets in Dockerfile | Dockerfile (env vars only) |
| T1207 (p8) | Container restart policy | `docker-compose.yml` |

---

## What UNIT-2 Must Add

- `app/repositories/ticket_repository.py` — TicketRepository
- `app/repositories/comment_repository.py` — CommentRepository (with `include_internal` filtering)
- `app/services/ticket_service.py` — TicketService (ownership enforcement, 404 on access violation)
- `app/services/comment_service.py` — CommentService (visibility filtering)
- `app/routers/tickets.py` — 5 ticket endpoints with rate limiting
- `app/routers/comments.py` — 2 comment endpoints with rate limiting
- `app/main.py` additions — mount ticket/comment routers
- Full test suite expansion for ticket/comment PBT properties
