# Unit of Work Dependencies — Support Ticket API

## Dependency Matrix

| Unit | Depends On | Dependency Type | Blocking |
|---|---|---|---|
| UNIT-1: Foundation | None | — | No |
| UNIT-2: Ticket & Comment API | UNIT-1 | Runtime + compile-time | Yes |

## Dependency Detail

### UNIT-2 depends on UNIT-1

| Artifact from UNIT-1 | Used by UNIT-2 |
|---|---|
| `app/models/user.py` (User) | Foreign key in Ticket/Comment repositories; returned in responses |
| `app/models/ticket.py` (Ticket) | TicketRepository, TicketService, ticket routers |
| `app/models/comment.py` (Comment) | CommentRepository, CommentService, comment routers |
| `app/dependencies/auth.py` (get_current_user) | All 7 ticket/comment endpoints inject this |
| `app/dependencies/auth.py` (require_agent) | PATCH /tickets/{id}/status, PATCH /tickets/{id}/assign |
| `app/database.py` (get_db) | All repositories in Unit 2 receive session via this |
| `app/config.py` (settings) | Rate limiter reads RATE_LIMIT_DEFAULT |
| Alembic migration (initial) | Unit 2 adds no new migrations — all tables defined in Unit 1 |

## Implementation Sequence

```
[UNIT-1: Foundation]
        |
        | (must complete before UNIT-2 starts)
        v
[UNIT-2: Ticket & Comment API]
        |
        v
   [Build and Test]
```

## Shared Resources

| Resource | Owner | Consumers |
|---|---|---|
| SQLite database file | UNIT-1 (creates schema) | UNIT-2 (reads/writes tickets and comments) |
| `app/models/` | UNIT-1 | UNIT-2 (imports User, Ticket, Comment) |
| `app/dependencies/auth.py` | UNIT-1 | UNIT-2 (all protected endpoints) |
| `tests/conftest.py` | UNIT-2 (created here) | Both units' tests |

## No Cross-Unit Service Calls

Both units are modules within the same monolith process. There are no network calls, message queues, or inter-process communications between units. The dependency is purely a **code dependency** — Unit 2 imports symbols defined in Unit 1.
