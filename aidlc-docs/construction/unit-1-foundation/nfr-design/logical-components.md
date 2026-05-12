# Logical Components — UNIT-1: Foundation

## Component Map

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  HTTP Request                                                               │
│       │                                                                     │
│  ┌────▼────────────────────────────────────────────────────────────────┐   │
│  │  FastAPI Application (app/main.py)                                  │   │
│  │  ├── Rate Limit Middleware (slowapi)                                 │   │
│  │  ├── Request Size Middleware (1 MB limit)                            │   │
│  │  ├── Exception Handlers (generic 500, passthrough 4xx)              │   │
│  │  └── Routers: /auth                                                  │   │
│  └────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────┐    ┌──────────────────────────────────────────┐  │
│  │  Auth Router        │    │  Auth Dependencies (app/dependencies/)    │  │
│  │  (app/routers/)     │───▶│  ├── get_db() → Session                  │  │
│  │  POST /auth/login   │    │  ├── get_current_user() → User            │  │
│  │  POST /auth/register│    │  └── require_agent() → User               │  │
│  └──────────┬──────────┘    └──────────────────┬───────────────────────┘  │
│             │                                   │                           │
│  ┌──────────▼──────────────────────────────────▼───────────────────────┐  │
│  │  AuthService (app/services/auth_service.py)                          │  │
│  │  ├── authenticate_user(db, username, password) → Optional[User]      │  │
│  │  ├── create_access_token(user) → str                                  │  │
│  │  ├── verify_token(token) → TokenData                                  │  │
│  │  ├── hash_password(plain) → str    [bcrypt, rounds=12]                │  │
│  │  └── verify_password(plain, hash) → bool                              │  │
│  └──────────┬──────────────────────────────────────────────────────────┘  │
│             │                                                               │
│  ┌──────────▼──────────────────────────────────────────────────────────┐  │
│  │  UserRepository (app/repositories/user_repository.py)               │  │
│  │  ├── find_by_username(db, username) → Optional[User]                 │  │
│  │  ├── find_by_id(db, user_id) → Optional[User]                        │  │
│  │  └── create(db, username, hashed_password, role) → User              │  │
│  └──────────┬──────────────────────────────────────────────────────────┘  │
│             │                                                               │
│  ┌──────────▼──────────────────────────────────────────────────────────┐  │
│  │  SQLAlchemy ORM (app/models/, app/database.py)                       │  │
│  │  ├── User model                                                       │  │
│  │  ├── Ticket model  (defined here for Alembic; no service yet)        │  │
│  │  ├── Comment model (defined here for Alembic; no service yet)        │  │
│  │  └── SQLite: ./data/support_tickets.db                               │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐  │
│  │  Configuration (app/core/config.py)                                  │  │
│  │  Settings (pydantic-settings): JWT_SECRET_KEY (required), etc.       │  │
│  └─────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Specifications

### LC-01: FastAPI Application (`app/main.py`)

**Responsibility**: Application entry point, middleware registration, exception handlers, router mounting.

**NFR responsibilities**:
- Creates `slowapi` `Limiter` instance with `get_remote_address` key function
- Registers `RateLimitExceeded` → HTTP 429 exception handler
- Registers generic `Exception` → HTTP 500 exception handler (SEC-QUALITY-03)
- Registers content-length middleware enforcing 1 MB limit (SEC-INPUT-06)
- Configures logging at startup (SEC-LOG-03)
- Sets `server_header=False` on uvicorn startup (SEC-API-04)

**Startup sequence**:
1. Load `Settings` via `get_settings()` — fails loudly if `JWT_SECRET_KEY` unset
2. Create SQLAlchemy engine with FK pragma event listener
3. Run `Base.metadata.create_all(bind=engine)` (dev convenience; Alembic used for migrations)
4. Mount routers
5. Register middleware and exception handlers

---

### LC-02: Settings (`app/core/config.py`)

**Responsibility**: Typed, validated configuration from environment variables.

**Fields**:

| Field | Type | Default | Required |
|---|---|---|---|
| `jwt_secret_key` | `str` | — | Yes (no default; startup fails if absent) |
| `jwt_algorithm` | `str` | `"HS256"` | No |
| `jwt_expire_minutes` | `int` | `60` | No |
| `database_url` | `str` | `"sqlite:///./data/support_tickets.db"` | No |

**Security properties**:
- `jwt_secret_key` missing → `ValidationError` at import (T76, SEC-SECRETS-01)
- `database_url` never logged or exposed in error messages (T2599, SEC-SECRETS-02)
- Singleton via `@lru_cache` on `get_settings()` — settings loaded once at startup

---

### LC-03: Database Module (`app/database.py`)

**Responsibility**: SQLAlchemy engine creation, session factory, `get_db` dependency.

**NFR properties**:
- `PRAGMA foreign_keys=ON` via `event.listens_for(engine, "connect")` (BR-DATA-04, REL-02)
- `check_same_thread=False` for SQLite + FastAPI threading
- `get_db()` generator: `try / yield db / finally db.close()` (T375, REL-01)
- `SessionLocal(autocommit=False, autoflush=False)` — explicit transaction control

---

### LC-04: ORM Models (`app/models/`)

Three models defined in UNIT-1 for migration integrity.

#### `app/models/user.py` — `User`

| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | PK, default=`uuid4`, immutable |
| `username` | `String(50)` | unique=True, nullable=False |
| `hashed_password` | `String` | nullable=False |
| `role` | `Enum(UserRole)` | nullable=False |
| `created_at` | `DateTime` | default=`utcnow`, immutable |

**Note**: `hashed_password` column name is deliberately long/explicit to prevent accidental exposure. Never appears in response schemas.

#### `app/models/ticket.py` — `Ticket`

| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | PK, default=`uuid4`, immutable |
| `title` | `String(200)` | nullable=False |
| `description` | `String(5000)` | nullable=False |
| `severity` | `Enum(Severity)` | nullable=False |
| `status` | `Enum(Status)` | nullable=False, default=`open` |
| `creator_id` | `UUID` | FK→users.id, nullable=False, immutable |
| `assignee_id` | `UUID` | FK→users.id, nullable=True |
| `created_at` | `DateTime` | default=`utcnow`, immutable |
| `updated_at` | `DateTime` | default=`utcnow`, onupdate=`utcnow` |

#### `app/models/comment.py` — `Comment`

| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | PK, default=`uuid4`, immutable |
| `ticket_id` | `UUID` | FK→tickets.id, nullable=False, immutable |
| `author_id` | `UUID` | FK→users.id, nullable=False, immutable |
| `body` | `String(5000)` | nullable=False |
| `is_internal` | `Boolean` | nullable=False, default=False |
| `created_at` | `DateTime` | default=`utcnow`, immutable |

**`models/__init__.py`** exports all three models so Alembic autogenerate detects them.

---

### LC-05: Pydantic Schemas (`app/schemas/`)

#### `app/schemas/user.py`

```
UserCreate          → request body for POST /auth/register
  - username: str (1–50 chars)
  - password: str (8–128 chars, validated: not username, not "password")
  - role: UserRole (employee | support_agent)

UserResponse        → response model for all User endpoints
  - id: UUID
  - username: str
  - role: UserRole
  - created_at: datetime
  [hashed_password: ABSENT — never in response]

TokenResponse       → response model for POST /auth/login
  - access_token: str
  - token_type: str (always "bearer")

LoginRequest        → request body for POST /auth/login (OAuth2 form data)
  - username: str
  - password: str
```

#### `app/schemas/token.py`

```
TokenData           → internal (not a response model): decoded JWT payload
  - user_id: UUID
  - role: UserRole
```

#### `app/schemas/ticket.py` (defined in Unit 1; used by Unit 2)

```
TicketCreate        → POST /tickets request
  - title: str (1–200 chars, stripped)
  - description: str (1–5000 chars, stripped)
  - severity: Severity

TicketResponse      → response for ticket endpoints
  - id, title, description, severity, status, creator_id, assignee_id, created_at, updated_at

TicketStatusUpdate  → PATCH /tickets/{id}/status request
  - status: Status

TicketAssignUpdate  → PATCH /tickets/{id}/assign request
  - assignee_id: UUID
```

#### `app/schemas/comment.py` (defined in Unit 1; used by Unit 2)

```
CommentCreate       → POST /tickets/{id}/comments request
  - body: str (1–5000 chars, stripped)
  - is_internal: bool (default False)

CommentResponse     → response for comment endpoints
  - id, ticket_id, author_id, body, is_internal, created_at
```

---

### LC-06: Auth Dependencies (`app/dependencies/auth.py`)

**Responsibility**: FastAPI dependency functions for authentication and authorization.

#### `get_current_user(token, db) → User`

1. `oauth2_scheme` extracts bearer token from `Authorization` header
2. Calls `AuthService.verify_token(token)` → `TokenData` or raises HTTP 401
3. Calls `UserRepository.find_by_id(db, token_data.user_id)` → `User` or raises HTTP 401
4. Returns `User` object to route handler

**Raises**:
- HTTP 401: token missing, expired, invalid signature, missing claims, user deleted

#### `require_agent(current_user) → User`

1. Calls `Depends(get_current_user)` (full auth chain)
2. Checks `current_user.role == UserRole.support_agent`
3. Returns `current_user` if agent; raises HTTP 403 if employee

**Error messages** (no enumeration):
- Token issues: `{"detail": "Could not validate credentials"}`
- Expired: `{"detail": "Token has expired"}`
- Role check: `{"detail": "Insufficient permissions"}`

---

### LC-07: AuthService (`app/services/auth_service.py`)

**Responsibility**: All authentication business logic — password hashing, JWT creation/verification, user authentication.

#### Security implementation details:

**`hash_password(plain: str) → str`**:
- `CryptContext(schemes=["bcrypt"], bcrypt__rounds=12)`
- Returns bcrypt hash string ($2b$12$...)

**`verify_password(plain: str, hashed: str) → bool`**:
- `context.verify(plain, hashed)`
- Returns False for any failure (wrong password, malformed hash)

**`authenticate_user(db, username, password) → Optional[User]`**:
- Retrieves user by username
- If not found: calls `verify_password(password, DUMMY_HASH)` (timing defense) → returns None
- If found: calls `verify_password(password, user.hashed_password)` → returns User or None
- Logs WARNING on failure (reason: "auth_failure", without username)

**`create_access_token(user: User) → str`**:
- Payload: `{"sub": str(user.id), "role": user.role.value, "exp": utcnow + timedelta(minutes=JWT_EXPIRE_MINUTES)}`
- Encodes with `jose.jwt.encode(payload, secret, algorithm="HS256")`

**`verify_token(token: str) → TokenData`**:
- `jose.jwt.decode(token, secret, algorithms=["HS256"])`
- Validates: signature, expiry (`exp`), required claims (`sub`, `role`)
- Raises HTTP 401 on any failure with appropriate detail message

**Module-level constant**:
```python
DUMMY_HASH = CryptContext(schemes=["bcrypt"], bcrypt__rounds=12).hash("dummy_password_for_timing")
```

---

### LC-08: UserRepository (`app/repositories/user_repository.py`)

**Responsibility**: DB CRUD for User entity. No business logic.

All methods use SQLAlchemy ORM query API — parameterized queries, no raw SQL.

```python
def find_by_username(db: Session, username: str) -> Optional[User]
def find_by_id(db: Session, user_id: UUID) -> Optional[User]
def create(db: Session, username: str, hashed_password: str, role: UserRole) -> User
```

`create()` raises `IntegrityError` on duplicate username (caught and re-raised as HTTP 409 by the router or service layer).

---

### LC-09: Auth Router (`app/routers/auth.py`)

**Responsibility**: HTTP endpoints for authentication. Thin layer — delegates to `AuthService`.

#### `POST /auth/register`
- Rate limit: `@limiter.limit("5/minute")`
- Request: `UserCreate`
- Response: `UserResponse` (HTTP 201)
- Calls: `AuthService.hash_password()` → `UserRepository.create()`
- On `IntegrityError`: raises HTTP 409

#### `POST /auth/login`
- Rate limit: `@limiter.limit("10/minute")`
- Request: `OAuth2PasswordRequestForm` (form data: `username`, `password`)
- Response: `TokenResponse` (HTTP 200)
- Calls: `AuthService.authenticate_user()` → on None: HTTP 401
- On success: `AuthService.create_access_token(user)` → returns token

Both endpoints handle errors with messages that do not reveal internals (SEC-AUTH-04, T517).

---

### LC-10: Migrations (`alembic/`)

**Responsibility**: Database schema versioning and evolution.

- `alembic init alembic` run at project init
- `alembic.ini` references `DATABASE_URL` from environment
- `env.py` imports `Base` from `app/models/__init__.py` — all three models auto-detected
- Initial migration: `alembic revision --autogenerate -m "initial schema"`
  - Creates `users`, `tickets`, `comments` tables
  - Adds unique constraint on `users.username`
  - Adds FK constraints

**Seed data** (`scripts/seed.py`):
- Creates 2 users: `employee_user` (role=employee), `agent_user` (role=support_agent)
- Passwords hashed via `AuthService.hash_password()`
- Passwords for seed users set via environment variables (not hardcoded in script)

---

## Component Dependencies

```
main.py
  ├── Settings (config.py)
  ├── database.py
  │     └── Settings (config.py)
  └── auth router (routers/auth.py)
        ├── AuthService (services/auth_service.py)
        │     ├── UserRepository (repositories/user_repository.py)
        │     │     └── User model (models/user.py)
        │     └── Settings (config.py)
        └── auth dependencies (dependencies/auth.py)
              ├── AuthService
              └── UserRepository

alembic/env.py
  └── models/__init__.py → User, Ticket, Comment
```

No circular dependencies. All dependencies flow downward (router → service → repository → model).
