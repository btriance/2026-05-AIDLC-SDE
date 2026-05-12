# Infrastructure Design — UNIT-2: Ticket & Comment API

## Status: No New Infrastructure Required

All infrastructure components were established in UNIT-1. UNIT-2 adds Python modules within the existing single-container, single-host deployment. No Dockerfile changes, no new Docker Compose services, no new volumes or networks.

---

## Infrastructure Inheritance from UNIT-1

| Component | UNIT-1 Established | UNIT-2 Change |
|---|---|---|
| Container image | `python:3.11-slim`, `appuser` uid 1000 | None |
| Dockerfile | Non-root user, `--no-server-header` | None |
| Docker Compose services | `migrate` + `api` | None |
| Database volume | `support_tickets_data:/app/data` | None |
| Network | `app_network` (bridge) | None |
| Port binding | `127.0.0.1:8000:8000` | None |
| Security hardening | `cap_drop: ALL`, `no-new-privileges`, restart policy | None |
| Migration strategy | Alembic `upgrade head` at container start | No new migrations needed |

---

## UNIT-2 Application Changes (Code Only)

The only changes UNIT-2 makes to the running application are:

1. **New Python modules added** (code generation will create these):
   - `app/repositories/ticket_repository.py`
   - `app/repositories/comment_repository.py`
   - `app/services/ticket_service.py`
   - `app/services/comment_service.py`
   - `app/routers/tickets.py`
   - `app/routers/comments.py`

2. **`app/main.py` updated** — two new `include_router()` calls added. No infrastructure impact.

3. **No schema migrations** — all ORM models (`Ticket`, `Comment`) were already defined and migrated in UNIT-1's `001_initial_schema.py`. UNIT-2 adds no new tables or columns.

---

## Deployment Procedure (Unchanged)

```bash
# Build and start (same as UNIT-1)
docker-compose up --build

# The migrate service runs: alembic upgrade head
# The api service starts: uvicorn app.main:app ...
```

No change to `.env` requirements — all variables established in UNIT-1:
- `JWT_SECRET_KEY` (required)
- `DATABASE_URL` (optional, defaults to sqlite file)
- `JWT_EXPIRE_MINUTES` (optional, defaults to 60)

---

## SD Elements Infrastructure CMs — UNIT-2 Status

All deployment-phase SD Elements CMs were addressed in UNIT-1 infrastructure design (T1174, T1191, T1196, T1186, T1207). No new deployment-phase CMs apply to UNIT-2.

The UNIT-2 code adds implementation of development-phase CMs (T378, T2598, T50, T31, T34, T2600, T2609, T1362) — these are addressed in code, not infrastructure.
