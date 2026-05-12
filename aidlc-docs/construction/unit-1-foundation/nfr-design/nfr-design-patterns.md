# NFR Design Patterns — UNIT-1: Foundation

## Overview

This document defines the design patterns applied to satisfy the NFRs from `nfr-requirements.md`. Each pattern maps to one or more SD Elements countermeasures and specifies the exact implementation approach for Code Generation.

---

## Pattern 1: JWT Authentication Middleware Chain

**Satisfies**: SEC-AUTH-01, SEC-AUTH-05, SEC-AUTH-06, SEC-API-01  
**SD Elements**: T1919 (p9), T20 (p9), T284 (p7), T281 (p8), T285 (p6)

### Design

The authentication chain is implemented as a FastAPI dependency tree. Every protected route declares `current_user: User = Depends(get_current_user)` in its signature. FastAPI resolves this before invoking the route handler.

```
Request → Route Handler
              ↓
         Depends(get_current_user)
              ↓
         OAuth2PasswordBearer(tokenUrl="/auth/login")
              → Extracts "Authorization: Bearer <token>" header
              → Returns token string (or raises 401 if missing)
              ↓
         AuthService.verify_token(token)
              → python-jose: decode with HS256, verify signature + exp
              → Raises 401 if expired, malformed, or missing claims
              → Returns TokenData(user_id, role)
              ↓
         UserRepository.find_by_id(db, token_data.user_id)
              → Live DB lookup — deleted users always rejected (BR-AUTH-08)
              → Raises 401 if user not found
              → Returns User ORM object
              ↓
         Route handler receives User object
```

**Key properties**:
- Tokens never validated without a live DB lookup (BR-AUTH-08)
- Missing `Authorization` header → HTTP 401 (not 403)
- Expired token → HTTP 401 `{"detail": "Token has expired"}`
- Invalid signature → HTTP 401 `{"detail": "Could not validate credentials"}`
- Token never logged; only `user.id` used in security log entries

### Agent-Only Guard

```
Depends(require_agent)
    ↓
Depends(get_current_user)  [full chain above]
    ↓
Check: current_user.role == UserRole.support_agent
    → Raises HTTP 403 if employee tries agent-only action
```

---

## Pattern 2: bcrypt Password Lifecycle

**Satisfies**: SEC-AUTH-03, SEC-CRYPT-01, SEC-CRYPT-02, SEC-CRYPT-03  
**SD Elements**: T7 (p6), T59 (p8), T151 (p7), T60 (p8)

### Design

All password operations go through `AuthService` — no direct `passlib` calls from repositories or routes.

```
Registration:
  UserCreate.password (Pydantic-validated: 8–128 chars)
      ↓
  AuthService.hash_password(plain_password)
      → passlib CryptContext(schemes=["bcrypt"], deprecated="auto")
      → bcrypt.hashpw with rounds=12 (≈250ms)
      → Returns "$2b$12$..." string
      ↓
  UserRepository.create(db, username, hashed_password, role)
      → Stores only the hash — plaintext never reaches DB layer

Login:
  AuthService.authenticate_user(db, username, password)
      ↓
  UserRepository.find_by_username(db, username)
      → If None: call passlib.verify(password, DUMMY_HASH) anyway  ← timing defense
      → If found: call passlib.verify(password, user.hashed_password)
      ↓
  Returns User on success, None on failure (uniform timing)
```

**DUMMY_HASH**: A pre-computed bcrypt hash of a random string, stored as a module-level constant in `auth_service.py`. Ensures the code path for "user not found" runs bcrypt verification rather than short-circuiting — preventing timing oracle attacks (SEC-AUTH-04, T73).

---

## Pattern 3: Password Validation (Pydantic Schema)

**Satisfies**: SEC-AUTH-02  
**SD Elements**: T5 (p5), T4 (p5), T31 (p5)

### Design

`UserCreate` Pydantic schema enforces password rules via `@field_validator`:

```python
class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole

    @field_validator("password")
    @classmethod
    def password_not_username(cls, v: str, info) -> str:
        # Reject context-specific words (NIST SP 800-63B)
        if "username" in info.data and v.lower() == info.data["username"].lower():
            raise ValueError("Password cannot be the same as username")
        if v.lower() == "password":
            raise ValueError("Password is too common")
        return v
```

Violations: HTTP 422 with field-level error detail (Pydantic default).

---

## Pattern 4: Request Input Validation

**Satisfies**: SEC-INPUT-01 through SEC-INPUT-06  
**SD Elements**: T38 (p10), T31 (p5), T34 (p5), T1148 (p6), T74 (p5), T536 (p8)

### Design

**Layer 1 — FastAPI/Pydantic (automatic)**:
- All request bodies parsed as Pydantic models; malformed JSON → HTTP 422
- Enum fields validated against allowed values; unknown values → HTTP 422
- UUID path parameters: Pydantic `UUID` type; malformed UUIDs → HTTP 422
- String length constraints: `min_length`, `max_length` on all string fields

**Layer 2 — SQLAlchemy ORM (automatic)**:
- All SQL generated from ORM method calls — parameterized queries by default
- No `text()` or string concatenation in any repository method

**Layer 3 — Application-level strip**:
- Text content fields (ticket title, description, comment body) stripped of leading/trailing whitespace before persistence
- Empty-after-strip values rejected by `min_length=1` validator

**Request size limit**:
- Uvicorn configured with `--limit-max-requests` is not the right knob here; instead, add a middleware that checks `Content-Length` header and returns HTTP 413 for bodies exceeding 1 MB.

---

## Pattern 5: Authorization Enforcement (Object-Level)

**Satisfies**: SEC-AUTHZ-01, SEC-AUTHZ-02, SEC-AUTHZ-03, SEC-AUTHZ-04  
**SD Elements**: T184 (p9), T378 (p8), T2598 (p8), T338 (p7), T50 (p8)

### Design

Authorization is enforced at the **service layer**, not the router layer. Routers are thin — they extract inputs and pass `current_user` to services.

```
TicketService.get_ticket(db, ticket_id, current_user):
    ticket = TicketRepository.find_by_id(db, ticket_id)
    if ticket is None:
        raise HTTPException(404)
    if current_user.role == UserRole.employee and ticket.creator_id != current_user.id:
        raise HTTPException(404)   # 404, not 403 — prevents ID enumeration
    return ticket

CommentService.list_comments(db, ticket_id, current_user):
    # Verify ticket access first (same ownership check)
    ticket = TicketService.get_ticket(db, ticket_id, current_user)
    include_internal = (current_user.role == UserRole.support_agent)
    return CommentRepository.find_by_ticket(db, ticket_id, include_internal)
```

`CommentRepository.find_by_ticket(include_internal)` enforces visibility **at the SQL layer**:
```python
query = db.query(Comment).filter(Comment.ticket_id == ticket_id)
if not include_internal:
    query = query.filter(Comment.is_internal == False)
return query.order_by(Comment.created_at).all()
```

This is a defense-in-depth approach: authorization is enforced at both the service layer (ticket ownership) and the query layer (comment visibility).

---

## Pattern 6: Rate Limiting

**Satisfies**: PERF-03 (request limits), SEC-AUTH-08 (brute-force throttling)  
**SD Elements**: T1362 (p8), T6 (p5), T70 (p8), T517 (p6)

### Design

slowapi wraps FastAPI. A single `Limiter` instance is created at module level in `app/main.py` and shared across routers.

```python
# app/main.py
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
```

Routes declare their limit via decorator:
```python
@router.post("/login")
@limiter.limit("10/minute")
async def login(request: Request, ...):
    ...
```

Rate limit exceeded → HTTP 429 with `Retry-After` header.

**Key design decision**: Key function is `get_remote_address` (IP-based). For an internal tool behind a reverse proxy, ensure the proxy forwards `X-Forwarded-For` and configure slowapi to trust that header. If not behind a proxy, IP keying is direct and correct.

---

## Pattern 7: Secret & Configuration Management

**Satisfies**: SEC-SECRETS-01, SEC-SECRETS-02  
**SD Elements**: T76 (p10), T1186 (p10), T2599 (p9), T49 (p7)

### Design

All configuration loaded via `pydantic-settings` `BaseSettings`:

```python
class Settings(BaseSettings):
    jwt_secret_key: str                    # No default — startup fails if unset
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    database_url: str = "sqlite:///./data/support_tickets.db"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
```

`jwt_secret_key` has **no default value**. If the environment variable `JWT_SECRET_KEY` is absent, pydantic raises `ValidationError` at import time — the application fails to start rather than running with a weak or missing secret.

**Settings singleton** via `@lru_cache`:
```python
@lru_cache
def get_settings() -> Settings:
    return Settings()
```

Accessible in dependencies via `settings: Settings = Depends(get_settings)`.

---

## Pattern 8: Database Session Lifecycle

**Satisfies**: PERF-02, REL-01, REL-02  
**SD Elements**: T375 (p6), T19 (p8), T38 (p10)

### Design

```python
# app/database.py
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},  # SQLite thread safety for FastAPI
)

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")    # REL-02: FK enforcement
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db() -> Generator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()   # T375: always release resources
```

`check_same_thread=False` is required for SQLite with FastAPI's async threading model. SQLAlchemy's session-per-request pattern ensures no cross-request contamination.

---

## Pattern 9: Error Handling & Information Suppression

**Satisfies**: SEC-QUALITY-03, SEC-API-02  
**SD Elements**: T159 (p5), T2139 (p7), T403 (p5)

### Design

Two exception handler registrations in `app/main.py`:

**1. HTTP exceptions (expected business errors)** — pass through FastAPI default handler:
- HTTP 401, 403, 404, 409, 422, 429 returned with their `detail` field (set explicitly by service layer)
- No stack traces

**2. Unhandled exceptions (500s)** — generic handler:
```python
@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception", exc_info=exc, extra={"path": request.url.path})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
```

All `HTTPException` raises in services use pre-defined messages — no dynamic construction from exception messages or DB errors.

---

## Pattern 10: Structured Security Logging

**Satisfies**: SEC-LOG-01, SEC-LOG-02, SEC-LOG-03  
**SD Elements**: T45 (p5), T46 (p4), T71 (p3)

### Design

Standard Python `logging` module. Logger configured in `app/main.py` at startup:

```python
import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s"
)
```

Security events logged with structured fields (using `extra={}` dict):

| Event | Level | Fields |
|---|---|---|
| Login success | INFO | `user_id`, `ip` |
| Login failure | WARNING | `reason` (generic: "auth_failure"), `ip` — NOT username |
| Registration | INFO | `user_id`, `role` |
| Token invalid | WARNING | `reason` ("expired"/"invalid_signature"/"missing_claims"), `ip` |
| Rate limit hit | WARNING | `ip`, `endpoint` |
| Auth 403 | WARNING | `user_id`, `endpoint` |

**Never logged**: passwords, JWT token values, usernames in security logs, ticket/comment content.

---

## Pattern 11: Response Schema Filtering

**Satisfies**: SEC-API-02, SEC-LOG-02  
**SD Elements**: T2139 (p7), T46 (p4)

### Design

All routes declare `response_model` explicitly. The `response_model` Pydantic class is a separate `UserResponse` (not `UserCreate`) that excludes `hashed_password`:

```python
class UserResponse(BaseModel):
    id: UUID
    username: str
    role: UserRole
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
```

FastAPI serializes ORM objects through this schema — `hashed_password` is simply absent from the response class and therefore never serialized. No explicit field exclusion needed.

Same pattern for `TicketResponse` and `CommentResponse` — only explicitly listed fields appear in responses.

---

## Pattern Summary

| Pattern | Primary Files | Key SD Elements |
|---|---|---|
| JWT Auth Chain | `app/dependencies/auth.py`, `app/services/auth_service.py` | T1919, T20 |
| bcrypt Lifecycle | `app/services/auth_service.py` | T7, T59, T151 |
| Password Validation | `app/schemas/user.py` | T5, T31 |
| Input Validation | `app/schemas/*.py`, `app/repositories/*.py` | T38, T31, T34 |
| Object Authorization | `app/services/*.py`, `app/repositories/comment_repository.py` | T184, T378, T2598 |
| Rate Limiting | `app/main.py`, `app/routers/*.py` | T1362, T6 |
| Secret Management | `app/core/config.py` | T76, T1186 |
| DB Session Lifecycle | `app/database.py` | T375, T19 |
| Error Handling | `app/main.py` | T159, T2139 |
| Security Logging | All services + dependencies | T45, T46, T71 |
| Response Filtering | `app/schemas/*.py`, all routers | T2139, T46 |
