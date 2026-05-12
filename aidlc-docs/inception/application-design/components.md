# Components — Support Ticket API

## Architecture Overview

Layer-driven FastAPI monolith. Each horizontal layer is a package; all domains (auth, tickets, comments) are distributed across layers.

```
app/
├── main.py              # App factory, router registration, lifespan
├── config.py            # Settings loaded from environment variables
├── database.py          # SQLAlchemy engine, session factory, get_db dependency
├── models/              # SQLAlchemy ORM model classes
├── schemas/             # Pydantic v2 request/response schemas
├── repositories/        # Database query encapsulation (Repository pattern)
├── services/            # Business logic and orchestration
├── routers/             # FastAPI route handlers
└── dependencies/        # FastAPI DI functions (auth, role guards)
```

---

## Component: Models Layer (`app/models/`)

**Purpose**: SQLAlchemy ORM declarative models mapping Python classes to database tables.

**Responsibilities**:
- Define all database table schemas
- Express relationships between tables (ForeignKey, relationship())
- Provide the single source of truth for the data schema
- Used by Alembic for migration generation

**Components**:

### `app/models/user.py` — User
- Represents a system user (employee or support agent)
- Fields: id (UUID PK), username (unique), hashed_password, role (enum), created_at
- Role enum values: `employee`, `support_agent`

### `app/models/ticket.py` — Ticket
- Represents a support ticket
- Fields: id (UUID PK), title, description, severity (enum), status (enum), creator_id (FK→User), assignee_id (FK→User, nullable), created_at, updated_at
- Severity enum: `low`, `medium`, `high`
- Status enum: `open`, `in_progress`, `resolved`, `closed`
- Relationships: creator (→User), assignee (→User), comments (→List[Comment])

### `app/models/comment.py` — Comment
- Represents a comment or internal note on a ticket
- Fields: id (UUID PK), ticket_id (FK→Ticket), author_id (FK→User), body, is_internal (bool), created_at
- Relationships: ticket (→Ticket), author (→User)

---

## Component: Schemas Layer (`app/schemas/`)

**Purpose**: Pydantic v2 models for request validation and response serialization.

**Responsibilities**:
- Validate all incoming request bodies
- Define the shape of all API responses
- Prevent raw ORM model objects from leaking to the API boundary
- Document the API contract

**Components**:

### `app/schemas/auth.py`
- `LoginRequest` — username, password
- `RegisterRequest` — username, password, role
- `TokenResponse` — access_token, token_type
- `TokenData` — user_id, role (extracted from JWT payload)

### `app/schemas/ticket.py`
- `TicketCreate` — title, description, severity
- `TicketResponse` — all ticket fields including creator/assignee info
- `TicketListResponse` — list of TicketResponse items
- `StatusUpdate` — status (validated against allowed values)
- `AssignSelf` — no body needed (agent assigns themselves)

### `app/schemas/comment.py`
- `CommentCreate` — body, is_internal (employees always False)
- `CommentResponse` — id, ticket_id, author info, body, is_internal, created_at

---

## Component: Repository Layer (`app/repositories/`)

**Purpose**: Encapsulate all database query logic. Route handlers and services never write raw SQL or ORM queries — they call repository methods.

**Responsibilities**:
- Own all SQLAlchemy session interactions
- Provide a clean, testable query interface
- Abstract persistence details from business logic
- Enforce query constraints (e.g., creator filtering)

**Components**:

### `app/repositories/user_repository.py` — UserRepository
- Query and persist User records
- Methods: find_by_username, find_by_id, create

### `app/repositories/ticket_repository.py` — TicketRepository
- Query and persist Ticket records
- Methods: create, find_by_id, find_by_creator, find_all, update_status, update_assignee

### `app/repositories/comment_repository.py` — CommentRepository
- Query and persist Comment records
- Methods: create, find_by_ticket (visibility-aware), find_by_id

---

## Component: Service Layer (`app/services/`)

**Purpose**: Business logic orchestration. Services coordinate between repositories and enforce business rules. Route handlers call services, not repositories directly.

**Responsibilities**:
- Enforce business rules (e.g., employees can only comment on their own tickets)
- Orchestrate multi-repository operations
- Raise appropriate HTTP exceptions when rules are violated
- Own role-based data filtering logic (visibility rules)

**Components**:

### `app/services/auth_service.py` — AuthService
- Authentication logic: verify credentials, issue JWT
- Password hashing and verification

### `app/services/ticket_service.py` — TicketService
- Ticket lifecycle management
- Role-based access enforcement for tickets
- Status and assignment business rules

### `app/services/comment_service.py` — CommentService
- Comment creation with ownership verification
- Visibility filtering (strip internal notes for employees)

---

## Component: Router Layer (`app/routers/`)

**Purpose**: FastAPI route handler definitions. Thin layer that validates input (via Pydantic schemas), injects dependencies, calls services, and returns responses.

**Responsibilities**:
- Define HTTP method + path for each endpoint
- Declare all FastAPI dependencies (`Depends()`)
- Apply rate limit decorators
- Call service methods with validated inputs
- Return appropriately typed response schemas

**Components**:

### `app/routers/auth.py`
- POST /auth/login
- POST /auth/register

### `app/routers/tickets.py`
- POST /tickets
- GET /tickets
- GET /tickets/{ticket_id}
- PATCH /tickets/{ticket_id}/status
- PATCH /tickets/{ticket_id}/assign

### `app/routers/comments.py`
- POST /tickets/{ticket_id}/comments
- GET /tickets/{ticket_id}/comments

---

## Component: Dependencies (`app/dependencies/`)

**Purpose**: Reusable FastAPI `Depends()` functions for authentication and role-based authorization.

**Responsibilities**:
- Decode and validate JWT on every protected request
- Load the current authenticated user from the database
- Provide role guard functions (require_agent) for route-level authorization

**Components**:

### `app/dependencies/auth.py`
- `get_current_user` — decodes JWT Bearer token, fetches User from DB, raises 401 on failure
- `require_agent` — asserts current_user.role == support_agent, raises 403 on failure

---

## Component: Database (`app/database.py`)

**Purpose**: SQLAlchemy engine and session factory setup.

**Responsibilities**:
- Create the SQLAlchemy engine connected to SQLite
- Provide `SessionLocal` session factory
- Expose `get_db()` FastAPI dependency that yields a per-request session
- Handle session lifecycle (open, commit, close)

---

## Component: Config (`app/config.py`)

**Purpose**: Centralized settings management via `pydantic-settings`.

**Responsibilities**:
- Load all configuration from environment variables
- Provide defaults for development
- Expose a singleton `settings` object used throughout the app
- Settings include: DATABASE_URL, JWT_SECRET_KEY, JWT_ALGORITHM, JWT_EXPIRE_MINUTES, RATE_LIMIT_DEFAULT

---

## Supporting Files

| File | Purpose |
|---|---|
| `alembic/` | Database migration environment and version scripts |
| `alembic.ini` | Alembic configuration |
| `seed.py` | Seed script: creates sample users, tickets, comments |
| `Dockerfile` | Container image definition |
| `docker-compose.yml` | Local dev environment (app + SQLite volume) |
| `.env.example` | Template for required environment variables |
| `requirements.txt` | Python dependencies |
| `tests/` | All test files (example-based + Hypothesis PBT) |
