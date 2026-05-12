# Code Generation Plan — UNIT-1: Foundation

## Unit Context

| Attribute | Value |
|---|---|
| Unit ID | UNIT-1 |
| Unit Name | Foundation — Auth, Data Layer & Project Scaffolding |
| Workspace Root | `/home/btriance/claude-test/aws-aidlc-sde` |
| Project Type | Greenfield monolith (layer-driven structure) |
| Blocked By | Nothing |
| Blocks | UNIT-2 |

## Requirements Coverage

| Requirement | Implemented By |
|---|---|
| FR-01: JWT auth (login, register) | Steps 20–25 |
| FR-02: RBAC (employee / support_agent) | Steps 21–23 |
| FR-03: Seed data | Step 32 |
| NFR-01: Tech stack (FastAPI, SQLite, JWT, bcrypt, Hypothesis, Docker) | Steps 1–41 |
| NFR-02: Rate limiting (slowapi) | Step 25 |
| NFR-03: PBT full enforcement | Steps 36–37 |
| NFR-04: SD Elements security | Steps 6, 21, 23, 25, 26 |
| NFR-05: DB + migrations + seed | Steps 27–32 |
| NFR-06: Docker Compose | Steps 40–41 |
| NFR-07: Pydantic validation | Steps 13–17 |

## PBT Properties Covered

| Property | Implemented In |
|---|---|
| PBT-U1-01: hash round-trip | Step 36 |
| PBT-U1-02: hash ≠ plaintext | Step 36 |
| PBT-U1-03: wrong password fails | Step 36 |
| PBT-U1-04: salt uniqueness | Step 36 |
| PBT-U1-05: user_id survives JWT round-trip | Step 36 |
| PBT-U1-06: role survives JWT round-trip | Step 36 |
| PBT-U1-07: expired tokens rejected | Step 36 |
| PBT-U1-08: tampered tokens rejected | Step 36 |
| PBT-U1-09: DB write/read round-trip | Step 37 |
| PBT-U1-10: username uniqueness enforced | Step 37 |
| PBT-U1-11: stateful uniqueness | Step 37 |

---

## Execution Steps

### Phase 1: Project Structure Setup

- [x] **Step 1**: Create directory skeleton
  - Create: `app/`, `app/core/`, `app/models/`, `app/schemas/`, `app/repositories/`, `app/services/`, `app/dependencies/`, `app/routers/`
  - Create: `alembic/`, `alembic/versions/`, `scripts/`, `tests/`, `tests/unit/`, `tests/integration/`
  - Create: `aidlc-docs/construction/unit-1-foundation/code/`

- [x] **Step 2**: Create `requirements.txt`
  - fastapi==0.110.0, uvicorn[standard]==0.27.1, sqlalchemy==2.0.29, alembic==1.13.1
  - python-jose[cryptography]==3.3.0, passlib[bcrypt]==1.7.4, slowapi==0.1.9, pydantic-settings==2.2.1
  - python-multipart==0.0.9 (required for OAuth2 form data)

- [x] **Step 3**: Create `requirements-dev.txt`
  - pytest==8.1.1, pytest-asyncio==0.23.6, httpx==0.27.0, hypothesis==6.100.0

- [x] **Step 4**: Create `.gitignore`
  - Ignore: `.env`, `data/`, `*.db`, `*.db-shm`, `*.db-wal`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.hypothesis/`

- [x] **Step 5**: Create `.env.example`
  - Template with `JWT_SECRET_KEY=CHANGEME_...`, `JWT_EXPIRE_MINUTES=60`, `LOG_LEVEL=INFO`

---

### Phase 2: Configuration & Database

- [x] **Step 6**: Create `app/core/config.py`
  - `Settings(BaseSettings)`: `jwt_secret_key: str` (no default), `jwt_algorithm: str = "HS256"`, `jwt_expire_minutes: int = 60`, `database_url: str = "sqlite:///./data/support_tickets.db"`
  - `@lru_cache def get_settings() -> Settings`
  - `SettingsConfigDict(env_file=".env")`

- [x] **Step 7**: Create `app/database.py`
  - `create_engine` with `connect_args={"check_same_thread": False}`
  - `@event.listens_for(engine, "connect")` → `PRAGMA foreign_keys=ON` + `PRAGMA journal_mode=WAL`
  - `SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)`
  - `def get_db() -> Generator: db = SessionLocal(); try: yield db; finally: db.close()`
  - `Base = declarative_base()`

- [x] **Step 8**: Create `app/__init__.py`, `app/core/__init__.py`
  - Empty init files

---

### Phase 3: ORM Models

- [x] **Step 9**: Create `app/models/__init__.py`
  - Import all 3 models: `from app.models.user import User`, `from app.models.ticket import Ticket`, `from app.models.comment import Comment`
  - Export `__all__` for Alembic autogenerate detection

- [x] **Step 10**: Create `app/models/user.py`
  - `UserRole(str, Enum)`: `employee = "employee"`, `support_agent = "support_agent"`
  - `User(Base)`: id (UUID PK default=uuid4), username (String(50) unique nullable=False), hashed_password (String nullable=False), role (Enum(UserRole) nullable=False), created_at (DateTime default=utcnow)
  - `__tablename__ = "users"`

- [x] **Step 11**: Create `app/models/ticket.py`
  - `Severity(str, Enum)`: `low`, `medium`, `high`
  - `TicketStatus(str, Enum)`: `open`, `in_progress`, `resolved`, `closed`
  - `Ticket(Base)`: id, title (String(200)), description (String(5000)), severity, status (default=open), creator_id (FK→users.id nullable=False), assignee_id (FK→users.id nullable=True), created_at (UTC), updated_at (UTC onupdate)
  - `__tablename__ = "tickets"`

- [x] **Step 12**: Create `app/models/comment.py`
  - `Comment(Base)`: id, ticket_id (FK→tickets.id nullable=False), author_id (FK→users.id nullable=False), body (String(5000)), is_internal (Boolean default=False nullable=False), created_at (UTC)
  - `__tablename__ = "comments"`

---

### Phase 4: Pydantic Schemas

- [x] **Step 13**: Create `app/schemas/__init__.py` — empty

- [x] **Step 14**: Create `app/schemas/token.py`
  - `TokenData(BaseModel)`: user_id: UUID, role: UserRole
  - `TokenResponse(BaseModel)`: access_token: str, token_type: str = "bearer"

- [x] **Step 15**: Create `app/schemas/user.py`
  - `UserCreate(BaseModel)`: username (str, min=1, max=50), password (str, min=8, max=128), role: UserRole
  - `@field_validator("password")` — reject if password == username (case-insensitive) or == "password"
  - `UserResponse(BaseModel)`: id: UUID, username: str, role: UserRole, created_at: datetime
  - `model_config = ConfigDict(from_attributes=True)`

- [x] **Step 16**: Create `app/schemas/ticket.py`
  - `TicketCreate`: title (str, min=1, max=200, stripped), description (str, min=1, max=5000, stripped), severity: Severity
  - `TicketResponse`: id, title, description, severity, status, creator_id, assignee_id (Optional[UUID]), created_at, updated_at; `from_attributes=True`
  - `TicketStatusUpdate`: status: TicketStatus
  - `TicketAssignUpdate`: assignee_id: UUID

- [x] **Step 17**: Create `app/schemas/comment.py`
  - `CommentCreate`: body (str, min=1, max=5000, stripped), is_internal: bool = False
  - `CommentResponse`: id, ticket_id, author_id, body, is_internal, created_at; `from_attributes=True`

---

### Phase 5: Repository Layer

- [x] **Step 18**: Create `app/repositories/__init__.py` — empty

- [x] **Step 19**: Create `app/repositories/user_repository.py`
  - `class UserRepository`
  - `def find_by_username(self, db: Session, username: str) -> Optional[User]`
    - `db.query(User).filter(User.username == username).first()`
  - `def find_by_id(self, db: Session, user_id: UUID) -> Optional[User]`
    - `db.query(User).filter(User.id == user_id).first()`
  - `def create(self, db: Session, username: str, hashed_password: str, role: UserRole) -> User`
    - Create User instance, `db.add()`, `db.commit()`, `db.refresh()`, return
  - Module-level singleton: `user_repository = UserRepository()`

---

### Phase 6: Service Layer

- [x] **Step 20**: Create `app/services/__init__.py` — empty

- [x] **Step 21**: Create `app/services/auth_service.py`
  - `pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)`
  - `DUMMY_HASH = pwd_context.hash("__dummy_timing_password__")` — module-level constant
  - `oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")`
  - `class AuthService`:
    - `def hash_password(self, plain: str) -> str` — `pwd_context.hash(plain)`
    - `def verify_password(self, plain: str, hashed: str) -> bool` — `pwd_context.verify(plain, hashed)`
    - `def authenticate_user(self, db: Session, username: str, password: str) -> Optional[User]`
      - Look up user; if not found: `verify_password(password, DUMMY_HASH)` then return None
      - If found: `verify_password(password, user.hashed_password)`; return user or None
      - Log WARNING on failure
    - `def create_access_token(self, user: User) -> str`
      - Payload: `{"sub": str(user.id), "role": user.role.value, "exp": utcnow + timedelta(minutes=settings.jwt_expire_minutes)}`
      - `jose.jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)`
    - `def verify_token(self, token: str) -> TokenData`
      - `jose.jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])`
      - Extract `sub` → UUID, `role` → UserRole; raise HTTP 401 on any error
  - Module-level singleton: `auth_service = AuthService()`

---

### Phase 7: Dependencies & Auth Router

- [x] **Step 22**: Create `app/dependencies/__init__.py` — empty

- [x] **Step 23**: Create `app/dependencies/auth.py`
  - `async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User`
    - Call `auth_service.verify_token(token)` → TokenData (raises 401 on failure)
    - Call `user_repository.find_by_id(db, token_data.user_id)`
    - If None: raise HTTP 401 `{"detail": "Could not validate credentials"}`
    - Return user
  - `async def require_agent(current_user: User = Depends(get_current_user)) -> User`
    - If `current_user.role != UserRole.support_agent`: raise HTTP 403 `{"detail": "Insufficient permissions"}`
    - Return current_user

- [x] **Step 24**: Create `app/routers/__init__.py` — empty

- [x] **Step 25**: Create `app/routers/auth.py`
  - `router = APIRouter(prefix="/auth", tags=["auth"])`
  - `@router.post("/register", response_model=UserResponse, status_code=201)`
    - `@limiter.limit("5/minute")`
    - Hash password via `auth_service.hash_password()`
    - Call `user_repository.create()`; catch `IntegrityError` → HTTP 409 `{"detail": "Username already registered"}`
    - Log INFO registration event (user_id, role)
  - `@router.post("/login", response_model=TokenResponse)`
    - `@limiter.limit("10/minute")`
    - Form data: `OAuth2PasswordRequestForm`
    - Call `auth_service.authenticate_user()`; if None → HTTP 401 `{"detail": "Incorrect username or password"}`
    - Call `auth_service.create_access_token(user)`; return `TokenResponse`
    - Log INFO on success, WARNING on failure

---

### Phase 8: Application Entry Point

- [x] **Step 26**: Create `app/main.py`
  - `app = FastAPI(title="Support Ticket API", version="1.0.0")`
  - slowapi: `limiter = Limiter(key_func=get_remote_address)`; `app.state.limiter = limiter`; register `RateLimitExceeded` handler
  - Request size middleware: check `Content-Length` header > 1 MB → HTTP 413
  - Generic exception handler: unhandled `Exception` → HTTP 500 `{"detail": "Internal server error"}` (log full traceback server-side)
  - Logging config: `logging.basicConfig(level=settings.log_level, format=...)`
  - `GET /health` → `{"status": "ok", "db": "ok"}` (tests DB connection)
  - Mount `auth_router`; Unit 2 will mount ticket/comment routers
  - `Base.metadata.create_all(bind=engine)` on startup (dev convenience)

---

### Phase 9: Database Migrations

- [x] **Step 27**: Create `alembic.ini`
  - `script_location = alembic`; `sqlalchemy.url = %(DATABASE_URL)s`

- [x] **Step 28**: Create `alembic/env.py`
  - Import `Base` from `app.models` and `get_settings()`
  - Set `target_metadata = Base.metadata`
  - Read `DATABASE_URL` from `get_settings().database_url`

- [x] **Step 29**: Create `alembic/script.py.mako`
  - Standard Alembic template

- [x] **Step 30**: Create `alembic/versions/001_initial_schema.py`
  - `revision = "001"`, `down_revision = None`
  - `upgrade()`: create tables `users`, `tickets`, `comments` with all columns and constraints
  - `downgrade()`: drop all three tables in reverse FK order

---

### Phase 10: Seed Script

- [x] **Step 31**: Create `scripts/__init__.py` — empty

- [x] **Step 32**: Create `scripts/seed.py`
  - Read passwords from env vars `SEED_EMPLOYEE_PASSWORD` and `SEED_AGENT_PASSWORD` (fail if absent)
  - Create `employee_user` (role=employee) and `agent_user` (role=support_agent) — idempotent (skip if username exists)
  - Create 3 tickets (creator=employee_user, various severities/statuses) — skip if tickets exist
  - Create 2 comments on ticket 1: one public (is_internal=False), one internal note (is_internal=True, author=agent_user) — skip if comments exist
  - Print summary of what was created/skipped

---

### Phase 11: Unit 1 Tests

- [x] **Step 33**: Create `tests/__init__.py` — empty

- [x] **Step 34**: Create `tests/conftest.py`
  - `@pytest.fixture` `db_session`: in-memory SQLite engine, create all tables, yield session, drop all
  - `@pytest.fixture` `client`: `TestClient(app)` with `get_db` dependency override using in-memory DB
  - `@pytest.fixture` `employee_token`: registers employee user, returns JWT
  - `@pytest.fixture` `agent_token`: registers agent user, returns JWT

- [x] **Step 35**: Create `tests/unit/__init__.py` — empty

- [x] **Step 36**: Create `tests/unit/test_auth_service.py`
  - PBT-U1-01: `@given(text(min_size=8, max_size=128))` — `verify_password(pwd, hash_password(pwd)) == True`
  - PBT-U1-02: `@given(text(min_size=1))` — `hash_password(pwd) != pwd`
  - PBT-U1-03: `@given(text(min_size=8), text(min_size=8))` with `assume(a != b)` — wrong password always fails
  - PBT-U1-04: `@given(text(min_size=8))` — two hashes of same input differ (bcrypt non-deterministic)
  - PBT-U1-05: `@given(...)` — user_id survives `create_access_token` → `verify_token` round-trip
  - PBT-U1-06: `@given(sampled_from([UserRole.employee, UserRole.support_agent]))` — role survives round-trip
  - PBT-U1-07: expired token (exp in past) always raises HTTP 401
  - PBT-U1-08: tampered token (one char changed) always raises HTTP 401

- [x] **Step 37**: Create `tests/unit/test_user_repository.py`
  - PBT-U1-09: `@given(...)` — write/read round-trip: `find_by_id(create(...).id)` returns identical User
  - PBT-U1-10: `@given(...)` — creating two users with same username raises `IntegrityError`
  - PBT-U1-11: Stateful test — `RuleBasedStateMachine`: register operations maintain unique usernames after each step

- [x] **Step 38**: Create `tests/integration/__init__.py` — empty

- [x] **Step 39**: Create `tests/integration/test_auth_routes.py`
  - `test_register_success`: POST /auth/register → 201, returns UserResponse (no hashed_password)
  - `test_register_duplicate`: second register with same username → 409
  - `test_register_weak_password`: password < 8 chars → 422
  - `test_register_password_equals_username`: → 422
  - `test_login_success`: valid credentials → 200, returns access_token + token_type
  - `test_login_wrong_password`: → 401, same message as user_not_found
  - `test_login_unknown_user`: → 401, same message as wrong_password
  - `test_get_current_user_valid_token`: call protected endpoint with valid token → 200
  - `test_get_current_user_expired_token`: → 401
  - `test_get_current_user_no_token`: → 401
  - `test_require_agent_employee_rejected`: employee token on agent endpoint → 403

---

### Phase 12: Deployment Artifacts

- [x] **Step 40**: Create `Dockerfile`
  - Base: `python:3.11-slim`
  - Create `appuser` (uid 1000)
  - `COPY requirements.txt` → `pip install --no-cache-dir`
  - `COPY . .` → `RUN mkdir -p /app/data && chown appuser:appgroup /app/data`
  - `USER appuser`
  - `EXPOSE 8000`
  - `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]`

- [x] **Step 41**: Create `docker-compose.yml`
  - `migrate` service: `alembic upgrade head`, volume, `service_completed_successfully`
  - `api` service: port `127.0.0.1:8000:8000`, `restart: on-failure:5`, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`, resource limits, healthcheck
  - Named volume `support_tickets_data`
  - Bridge network `app_network`

---

### Phase 13: Documentation

- [x] **Step 42**: Create `aidlc-docs/construction/unit-1-foundation/code/code-summary.md`
  - List all created files with brief descriptions
  - Note PBT properties implemented and which test covers each
  - Note SD Elements CMs implemented in each file
  - Note what Unit 2 must implement to complete the service

---

## Summary

| Phase | Steps | Files Created |
|---|---|---|
| Project Structure | 1–5 | 5 config/dependency files |
| Config & Database | 6–8 | 3 files |
| ORM Models | 9–12 | 4 files |
| Pydantic Schemas | 13–17 | 5 files |
| Repository Layer | 18–19 | 2 files |
| Service Layer | 20–21 | 2 files |
| Dependencies & Router | 22–25 | 4 files |
| App Entry Point | 26 | 1 file |
| Migrations | 27–30 | 4 files |
| Seed Script | 31–32 | 2 files |
| Tests | 33–39 | 7 files |
| Deployment | 40–41 | 2 files |
| Documentation | 42 | 1 file |
| **Total** | **42 steps** | **~42 files** |
