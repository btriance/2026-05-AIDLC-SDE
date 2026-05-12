# Tech Stack Decisions — UNIT-1: Foundation

## Decision Record

All tech stack decisions for Unit 1 were made during Requirements Analysis and confirmed throughout Functional Design. This document records the decisions with rationale, constraints, and SD Elements alignment.

---

## Language & Framework

| Component | Decision | Version | Rationale |
|---|---|---|---|
| Language | Python | 3.11+ | User-selected in Requirements Analysis (Q1=A) |
| Web Framework | FastAPI | 0.110+ | Async-capable, Pydantic-native, OpenAPI auto-docs, DI system |
| ASGI Server | Uvicorn | 0.27+ | Standard FastAPI production server |
| Dependency Injection | FastAPI `Depends()` | — | Built-in; used for DB sessions, auth, rate limiting |

**SD Elements Alignment**: FastAPI was not available in the SD Elements framework dropdown (Q110). Closest match: REST API framework. All REST-specific CMs (T184, T31, T2139, etc.) apply and are addressed in nfr-requirements.md.

---

## Database Layer

| Component | Decision | Version | Rationale |
|---|---|---|---|
| Database | SQLite | 3.x | User-selected (Q3=C). Suitable for internal tool, single-host deployment. Zero administration. |
| ORM | SQLAlchemy | 2.x | Industry-standard Python ORM; parameterized queries prevent SQL injection (T38) |
| Migrations | Alembic | 1.x | Official SQLAlchemy migration tool; required by NFR-05 for schema versioning |
| FK Enforcement | `PRAGMA foreign_keys = ON` | — | SQLite defaults to FK enforcement disabled; must be enabled via event listener |

**Constraint**: SQLite does not support concurrent write workloads. Single-host internal tool only. Migration to PostgreSQL possible without code changes due to SQLAlchemy abstraction.

---

## Authentication & Security

| Component | Decision | Version | Rationale |
|---|---|---|---|
| Auth Protocol | JWT (stateless) | — | User-selected (Q2=A). Stateless; no session store required. HS256 algorithm (T1919). |
| JWT Library | python-jose[cryptography] | 3.3+ | Widely-used Python JWT library; HMAC and RSA support |
| Password Hashing | passlib[bcrypt] | 1.7+ | Industry-standard; handles salt generation, bcrypt work factor ≥ 12 (T7, SEC-AUTH-03) |
| OAuth2 Bearer | FastAPI `OAuth2PasswordBearer` | — | Standard OAuth2 bearer token scheme; tokens in Authorization header (T281) |
| Config/Secrets | pydantic-settings | 2.x | Environment variable loading; `JWT_SECRET_KEY` has no default — fails loudly if unset (T76) |

**SD Elements key decisions**:
- HS256 chosen over RS256 (single service, shared secret simpler; non-repudiation not required)
- bcrypt work factor ≥ 12 rounds (≈ 250ms on modern hardware; acceptable for auth endpoints)
- Password min length 8 chars per NIST SP 800-63B / T5

---

## Rate Limiting

| Component | Decision | Version | Rationale |
|---|---|---|---|
| Rate Limiting | slowapi | 0.1+ | FastAPI-native rate limiting library; per-route `@limiter.limit()` decorators |
| Rate Limit Store | In-memory (default) | — | Single-instance deployment; Redis not needed |

**Per-Route Limits** (from Application Design + SD Elements T1362):

| Endpoint | Limit | SD Elements ref |
|---|---|---|
| `POST /auth/login` | 10/minute per IP | T1362 (API throttling), T6 (account lockout/throttling) |
| `POST /auth/register` | 5/minute per IP | T1362, T517 (anti-enumeration) |
| `PATCH /tickets/{id}/status` | 30/minute per user | T1362 |
| `PATCH /tickets/{id}/assign` | 30/minute per user | T1362 |
| `POST /tickets` | 30/minute per user | T1362 |
| `POST /tickets/{id}/comments` | 30/minute per user | T1362 |
| `GET /tickets`, `GET /tickets/{id}`, `GET /tickets/{id}/comments` | 60/minute per user | T1362 |

---

## Testing

| Component | Decision | Version | Rationale |
|---|---|---|---|
| PBT Framework | Hypothesis | 6.x | User-selected (PBT extension enabled); enforces all PBT-01 through PBT-10 rules |
| Unit Test Framework | pytest | 7.x | Standard Python test framework |
| Async Test Support | pytest-asyncio | 0.23+ | Required for async FastAPI route testing |
| HTTP Test Client | httpx | 0.26+ | FastAPI-recommended async HTTP client for integration tests |
| Test DB | SQLite in-memory | — | Isolated per-test database; Alembic migrations run against test DB |

---

## Infrastructure

| Component | Decision | Version | Rationale |
|---|---|---|---|
| Containerization | Docker | 24+ | User-selected (Q4=A, Q5=C). Consistent environments. (T308 comment added in SD Elements) |
| Orchestration | Docker Compose | v2 | Single-host on-premises deployment. No Kubernetes/ECS in scope. |
| Data Persistence | Docker Volume | — | SQLite file at `./data/support_tickets.db` mounted into container |
| Environment Config | `.env` file (dev), env vars (prod) | — | Loaded via pydantic-settings; secrets never committed (T76, T1186) |

---

## Dependency Pinning (Planned `requirements.txt`)

```
fastapi==0.110.0
uvicorn[standard]==0.27.1
sqlalchemy==2.0.29
alembic==1.13.1
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
slowapi==0.1.9
pydantic-settings==2.2.1
```

```
# requirements-dev.txt
pytest==8.1.1
pytest-asyncio==0.23.6
httpx==0.27.0
hypothesis==6.100.0
```

**SD Elements ref**: T186 (Use latest patches for third-party libraries, priority 10) — exact versions pinned; run `pip-audit` in CI.

---

## Decisions NOT Made (Out of Scope for Unit 1)

| Topic | Deferred To |
|---|---|
| Ticket/Comment repositories & services | UNIT-2 Functional Design |
| API endpoint routing for tickets/comments | UNIT-2 Code Generation |
| Internal note visibility logic | UNIT-2 |
| HTTPS/TLS termination | Infrastructure Design (reverse proxy) |
| Log aggregation | Infrastructure Design |
