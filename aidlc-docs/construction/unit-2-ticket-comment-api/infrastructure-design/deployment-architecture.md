# Deployment Architecture — UNIT-2: Ticket & Comment API

## Status: Fully Inherited from UNIT-1

See `aidlc-docs/construction/unit-1-foundation/infrastructure-design/deployment-architecture.md` for the complete deployment architecture.

---

## Updated API Surface (Post UNIT-2)

Once UNIT-2 code is deployed, the complete API surface of the running container is:

| Endpoint | Method | Auth | Added In |
|---|---|---|---|
| `/health` | GET | None | UNIT-1 |
| `/auth/register` | POST | None | UNIT-1 |
| `/auth/login` | POST | None | UNIT-1 |
| `/auth/me` | GET | Bearer JWT | UNIT-1 |
| `/tickets` | POST | Bearer JWT | UNIT-2 |
| `/tickets` | GET | Bearer JWT | UNIT-2 |
| `/tickets/{id}` | GET | Bearer JWT | UNIT-2 |
| `/tickets/{id}/status` | PATCH | Bearer JWT (agent only) | UNIT-2 |
| `/tickets/{id}/assign` | PATCH | Bearer JWT (agent only) | UNIT-2 |
| `/tickets/{id}/comments` | POST | Bearer JWT | UNIT-2 |
| `/tickets/{id}/comments` | GET | Bearer JWT | UNIT-2 |

All endpoints served by the single `api` Docker Compose service on `127.0.0.1:8000`.

---

## No Additional Operational Concerns

- No new environment variables
- No new volumes or persistent state beyond the existing SQLite database file
- No schema migrations required (Ticket and Comment tables already created by UNIT-1 migration)
- Container restart, health check, and resource limits unchanged
