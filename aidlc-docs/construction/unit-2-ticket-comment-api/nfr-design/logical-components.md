# Logical Components — UNIT-2: Ticket & Comment API

## Full Application Component Map (UNIT-1 + UNIT-2)

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│  HTTP Request                                                                   │
│       │                                                                         │
│  ┌────▼────────────────────────────────────────────────────────────────────┐   │
│  │  FastAPI Application (app/main.py)  [UNIT-1]                            │   │
│  │  ├── Rate Limit Middleware (slowapi)                                     │   │
│  │  ├── Request Size Middleware (1 MB)                                      │   │
│  │  ├── Exception Handlers (500, 4xx passthrough)                          │   │
│  │  └── Routers: /auth  /tickets  /tickets/{id}/comments  [UNIT-2 adds]   │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
│  ┌─────────────────────────┐  ┌─────────────────────────────────────────────┐ │
│  │  Ticket Router [U2]     │  │  Comment Router [U2]                        │ │
│  │  POST /tickets          │  │  POST /tickets/{id}/comments                │ │
│  │  GET  /tickets          │  │  GET  /tickets/{id}/comments                │ │
│  │  GET  /tickets/{id}     │  └──────────────┬──────────────────────────────┘ │
│  │  PATCH /tickets/{id}/.. │                 │                                 │
│  └────────────┬────────────┘                 │                                 │
│               │              Auth Dependencies (UNIT-1)                        │
│               │──────────────►  get_current_user()  /  require_agent()        │
│               │                                                                 │
│  ┌────────────▼────────────┐  ┌─────────────────────────────────────────────┐ │
│  │  TicketService [U2]     │  │  CommentService [U2]                        │ │
│  │  create_ticket()        │  │  add_comment()                              │ │
│  │  list_tickets()         │  │  list_comments()                            │ │
│  │  get_ticket()           │  │  (uses TicketService._get_authorized        │ │
│  │  update_status()        │  │   _ticket() internally)                     │ │
│  │  assign_ticket()        │  └──────────────┬──────────────────────────────┘ │
│  └────────────┬────────────┘                 │                                 │
│               │                              │                                 │
│  ┌────────────▼────────────┐  ┌─────────────▼──────────────────────────────┐ │
│  │  TicketRepository [U2]  │  │  CommentRepository [U2]                     │ │
│  │  create()               │  │  create()                                   │ │
│  │  find_by_id()           │  │  find_by_ticket(include_internal)           │ │
│  │  find_by_creator()      │  │  find_by_id()                               │ │
│  │  find_all()             │  └──────────────────────────────────────────── ┘ │
│  │  update_status()        │                                                   │
│  │  update_assignee()      │                                                   │
│  └────────────┬────────────┘                                                   │
│               │                                                                 │
│  ┌────────────▼────────────────────────────────────────────────────────────┐  │
│  │  SQLAlchemy ORM (app/models/)  [UNIT-1]                                 │  │
│  │  Ticket model  |  Comment model  |  User model                          │  │
│  │  SQLite: ./data/support_tickets.db                                      │  │
│  └─────────────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## UNIT-2 Component Specifications

### LC-11: Ticket Router (`app/routers/tickets.py`)

**Responsibility**: HTTP endpoints for ticket lifecycle. Thin layer — validates input, delegates to `TicketService`, returns typed response.

**Route table**:

| Method | Path | Auth | Rate Limit | Status |
|---|---|---|---|---|
| POST | `/tickets` | `get_current_user` | 30/min | 201 |
| GET | `/tickets` | `get_current_user` | 60/min | 200 |
| GET | `/tickets/{ticket_id}` | `get_current_user` | 60/min | 200 |
| PATCH | `/tickets/{ticket_id}/status` | `require_agent` | 30/min | 200 |
| PATCH | `/tickets/{ticket_id}/assign` | `require_agent` | 30/min | 200 |

**Design notes**:
- `POST /tickets`: uses `get_current_user` (not `require_agent`). `TicketService.create_ticket()` raises HTTP 403 if caller is an agent (FR-04: employees create tickets).
- `PATCH /tickets/{id}/assign`: request body not needed. Assignee is always `current_user.id`. No `AssignRequest` schema — the route reads assignee from `current_user`.
- All routes declare `response_model=TicketResponse` to prevent ORM object leakage.
- `request: Request` parameter required on all rate-limited routes (slowapi needs it for IP extraction).

**Error propagation**:
- `TicketService` raises `HTTPException` with pre-defined messages — router catches nothing (FastAPI handles 4xx/5xx automatically)

---

### LC-12: Comment Router (`app/routers/comments.py`)

**Responsibility**: HTTP endpoints for comment operations on tickets.

**Route table**:

| Method | Path | Auth | Rate Limit | Status |
|---|---|---|---|---|
| POST | `/tickets/{ticket_id}/comments` | `get_current_user` | 30/min | 201 |
| GET | `/tickets/{ticket_id}/comments` | `get_current_user` | 60/min | 200 |

**Design notes**:
- Both routes extract `ticket_id` from path as `UUID` (Pydantic type — HTTP 422 on malformed UUID)
- `response_model=CommentResponse` (or `List[CommentResponse]` for GET)
- `is_internal` field is included in `CommentResponse` — visible to all callers, but employees never receive comments where `is_internal=True` (SQL-level filter ensures this)

---

### LC-13: TicketService (`app/services/ticket_service.py`)

**Responsibility**: Ticket business logic — ownership enforcement, role-based listing, mutation operations.

**Security properties**:
- All ticket access routes through `_get_authorized_ticket()` — single point of ownership enforcement
- Agents pass ownership check transparently (role check skips the creator comparison)
- HTTP 404 used uniformly for "not found" and "not authorized" (Pattern 12)

**Method signatures**:

```python
class TicketService:
    def create_ticket(self, db: Session, data: TicketCreate, current_user: User) -> Ticket:
        # Raises HTTP 403 if current_user.role == support_agent
        # Delegates to TicketRepository.create()

    def list_tickets(self, db: Session, current_user: User, skip: int, limit: int) -> List[Ticket]:
        # employee → find_by_creator(current_user.id)
        # agent   → find_all()

    def get_ticket(self, db: Session, ticket_id: UUID, current_user: User) -> Ticket:
        # Calls _get_authorized_ticket()

    def update_status(self, db: Session, ticket_id: UUID, status: TicketStatus,
                      current_user: User) -> Ticket:
        # Calls _get_authorized_ticket(), then update_status()

    def assign_ticket(self, db: Session, ticket_id: UUID, current_user: User) -> Ticket:
        # Calls _get_authorized_ticket(), then update_assignee(current_user.id)

    def _get_authorized_ticket(self, db: Session, ticket_id: UUID,
                                current_user: User) -> Ticket:
        # Pattern 12 implementation
```

**Logging** (INFO/WARNING, user_id only — never ticket content):
- `create_ticket`: INFO `{"event": "ticket_created", "user_id": ..., "ticket_id": ...}`
- `update_status`: INFO `{"event": "ticket_status_updated", "user_id": ..., "ticket_id": ..., "new_status": ...}`
- `assign_ticket`: INFO `{"event": "ticket_assigned", "user_id": ..., "ticket_id": ...}`
- `_get_authorized_ticket` ownership failure: WARNING `{"event": "ticket_access_denied", "user_id": ..., "ticket_id": ...}`

---

### LC-14: CommentService (`app/services/comment_service.py`)

**Responsibility**: Comment business logic — visibility determination, is_internal override, ticket access delegation.

**Security properties**:
- Delegates ticket access check to `TicketService._get_authorized_ticket()` (reuse, not duplication)
- Determines `include_internal` from caller role before calling repository
- Silently forces `is_internal=False` for employee authors (Pattern 13)

**Method signatures**:

```python
class CommentService:
    def add_comment(self, db: Session, ticket_id: UUID, data: CommentCreate,
                    current_user: User) -> Comment:
        # Delegates ticket access to TicketService._get_authorized_ticket()
        # Forces is_internal=False if current_user.role == employee
        # Delegates to CommentRepository.create()

    def list_comments(self, db: Session, ticket_id: UUID,
                      current_user: User) -> List[Comment]:
        # Delegates ticket access to TicketService._get_authorized_ticket()
        # include_internal = (current_user.role == support_agent)
        # Delegates to CommentRepository.find_by_ticket(include_internal)
```

**Note on service coupling**: `CommentService` depends on `TicketService` (not `TicketRepository`) for the ownership check. This ensures the ownership logic lives in exactly one place and any future changes to ownership semantics are automatically inherited by comment operations.

---

### LC-15: TicketRepository (`app/repositories/ticket_repository.py`)

**Responsibility**: DB CRUD for Ticket entity. No business logic or authorization.

**All methods**: ORM-only, parameterized queries, no raw SQL.

```python
class TicketRepository:
    def create(self, db: Session, title: str, description: str,
               severity: Severity, creator_id: UUID) -> Ticket:
        # Creates Ticket(id=uuid4(), status=TicketStatus.open, assignee_id=None, ...)

    def find_by_id(self, db: Session, ticket_id: UUID) -> Optional[Ticket]:
        # db.query(Ticket).filter(Ticket.id == ticket_id).first()

    def find_by_creator(self, db: Session, creator_id: UUID,
                        skip: int, limit: int) -> List[Ticket]:
        # filter(Ticket.creator_id == creator_id).offset(skip).limit(limit).all()

    def find_all(self, db: Session, skip: int, limit: int) -> List[Ticket]:
        # .offset(skip).limit(limit).all()

    def update_status(self, db: Session, ticket: Ticket,
                      status: TicketStatus) -> Ticket:
        # Sets ticket.status and ticket.updated_at; commits; refreshes

    def update_assignee(self, db: Session, ticket: Ticket,
                        assignee_id: UUID) -> Ticket:
        # Sets ticket.assignee_id and ticket.updated_at; commits; refreshes
```

---

### LC-16: CommentRepository (`app/repositories/comment_repository.py`)

**Responsibility**: DB CRUD for Comment entity. Contains SQL-level visibility filter (Pattern 13).

```python
class CommentRepository:
    def create(self, db: Session, ticket_id: UUID, author_id: UUID,
               body: str, is_internal: bool) -> Comment:
        # Creates Comment(id=uuid4(), ...)

    def find_by_ticket(self, db: Session, ticket_id: UUID,
                       include_internal: bool) -> List[Comment]:
        # query = db.query(Comment).filter(Comment.ticket_id == ticket_id)
        # if not include_internal:
        #     query = query.filter(Comment.is_internal == False)
        # return query.order_by(Comment.created_at).all()

    def find_by_id(self, db: Session, comment_id: UUID) -> Optional[Comment]:
        # db.query(Comment).filter(Comment.id == comment_id).first()
```

**`find_by_ticket` ordering**: `order_by(Comment.created_at)` — chronological, oldest first. Consistent and deterministic.

---

### LC-17: Updated `app/main.py` (UNIT-2 additions)

UNIT-2 requires mounting two new routers in `app/main.py`:

```python
from app.routers import tickets, comments

app.include_router(tickets.router)
app.include_router(comments.router, prefix="/tickets")
```

**Note**: `comments.router` is mounted under `/tickets` prefix so that comment URLs are `/tickets/{ticket_id}/comments` as specified. The comment router itself declares routes as `/{ticket_id}/comments`.

No other changes to `app/main.py` — all middleware, exception handlers, and infrastructure remain from UNIT-1.

---

## Full Component Dependency Graph (UNIT-1 + UNIT-2)

```
main.py
  ├── Settings (config.py)
  ├── database.py → Settings
  ├── limiter.py  (shared Limiter instance)
  ├── auth router [U1]
  │     ├── AuthService → UserRepository → User model
  │     └── auth dependencies → AuthService, UserRepository
  ├── ticket router [U2]
  │     ├── TicketService → TicketRepository → Ticket model
  │     ├── CommentService → CommentRepository → Comment model
  │     │     └── (also uses TicketService._get_authorized_ticket)
  │     └── auth dependencies (get_current_user, require_agent) [U1]
  └── comment router [U2]
        ├── CommentService [same as above]
        └── auth dependencies [U1]

alembic/env.py
  └── models/__init__.py → User, Ticket, Comment
```

**No circular dependencies**:
- Routers depend on services and dependencies; never the reverse
- `CommentService` depends on `TicketService` for the ownership check (one-way)
- Repositories depend only on models; never on services or routers
- All dependencies flow: Router → Service → Repository → Model
