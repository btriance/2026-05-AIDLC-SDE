# Tech Stack Decisions — UNIT-2: Ticket & Comment API

## Status: No New Decisions Required

All tech stack decisions were established in UNIT-1. UNIT-2 reuses the same stack without modification.

---

## Inherited Stack (from UNIT-1)

| Component | Technology | Version |
|---|---|---|
| Language | Python | 3.11 |
| Framework | FastAPI | 0.110.x |
| ORM | SQLAlchemy | 2.x |
| Database | SQLite | (stdlib) |
| Migrations | Alembic | 1.13.x |
| Auth | python-jose[cryptography] | 3.3.x |
| Password hashing | passlib[bcrypt] | 1.7.x |
| Rate limiting | slowapi | 0.1.x |
| Settings | pydantic-settings | 2.x |
| Validation | Pydantic | 2.x |
| Testing | pytest | 7.x |
| PBT | hypothesis | 6.x |
| HTTP test client | httpx + starlette TestClient | — |
| Container | Docker + Docker Compose | — |

---

## UNIT-2 Library Usage

UNIT-2 introduces no new library dependencies. All imports are from modules already in `requirements.txt`:

```python
# Used in UNIT-2 (already in requirements.txt from UNIT-1)
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from slowapi import Limiter
from app.limiter import limiter              # shared instance
from app.dependencies.auth import get_current_user, require_agent
from app.models.ticket import Ticket, Severity, TicketStatus
from app.models.comment import Comment
from app.schemas.ticket import TicketCreate, TicketResponse, StatusUpdate, AssignUpdate
from app.schemas.comment import CommentCreate, CommentResponse
from app.database import get_db
```

---

## Rate Limit Implementation Pattern

Consistent with UNIT-1 auth router pattern:

```python
# In routers/tickets.py
from app.limiter import limiter

router = APIRouter(prefix="/tickets", tags=["tickets"])

@router.post("/", response_model=TicketResponse, status_code=201)
@limiter.limit("30/minute")
async def create_ticket(request: Request, ...):
    ...

@router.get("/", response_model=List[TicketResponse])
@limiter.limit("60/minute")
async def list_tickets(request: Request, ...):
    ...
```

The `request: Request` parameter is required by slowapi for IP extraction even when not otherwise used.

---

## Pagination Implementation Pattern

Consistent with SCALE-02 from UNIT-1 NFR requirements:

```python
# Query parameter injection via FastAPI
async def list_tickets(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
```

Default limit: 100 (internal tool, low volume expected). Max limit: 100.
