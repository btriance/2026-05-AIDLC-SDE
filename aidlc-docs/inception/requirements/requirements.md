# Requirements Document — Support Ticket API

## Intent Analysis

| Attribute | Value |
|---|---|
| **User Request** | Build a complete backend service for an internal support ticket system |
| **Request Type** | New Project (Greenfield) |
| **Scope** | System-wide — full REST API with auth, business logic, data model, and tests |
| **Complexity** | Moderate-Complex — role-based access control, multi-entity domain, business rules |
| **Risk** | Medium — internal tool with on-premises deployment; handles employee data |

---

## Functional Requirements

### FR-01: User Authentication
- The system MUST support user login using a username/password credential pair
- On successful login, the system MUST return a JWT (JSON Web Token) for subsequent authenticated requests
- JWTs MUST carry the user's ID and role (employee or support_agent)
- The system MUST validate JWT tokens on every protected endpoint
- Expired or invalid tokens MUST return HTTP 401 Unauthorized

### FR-02: Role-Based Authorization
- Two roles are supported: `employee` and `support_agent`
- Role MUST be encoded in the JWT and enforced server-side on every relevant endpoint
- Unauthorized access attempts MUST return HTTP 403 Forbidden

### FR-03: User Registration / Seed Data
- The system MUST provide seed data that creates at least one employee and one support agent user
- User records MUST include: id, username, hashed password, role, created_at

### FR-04: Ticket Creation (Employee)
- Authenticated employees MUST be able to create a ticket
- Required fields: title, description, severity (`low` | `medium` | `high`)
- System assigns: id (UUID), status (`open`), creator (current user), created_at, updated_at
- assignee defaults to null on creation

### FR-05: Ticket Listing
- Employees MUST see only tickets they created (filtered by creator)
- Support agents MUST see all tickets
- Response MUST include all ticket fields (id, title, description, severity, status, creator, assignee, created_at, updated_at)
- Internal notes (comments) MUST NOT be surfaced in ticket list responses

### FR-06: Ticket Detail
- Employees MUST be able to view any specific ticket they created; attempting to view another user's ticket MUST return HTTP 404
- Support agents MUST be able to view any ticket
- Ticket detail response includes the ticket fields plus its visible comments
- Employees see only user-visible comments; support agents see all comments (including internal notes)

### FR-07: Ticket Status Update (Support Agent Only)
- Support agents MUST be able to update a ticket's status
- Valid statuses: `open`, `in_progress`, `resolved`, `closed`
- Invalid status values MUST return HTTP 422 Unprocessable Entity
- updated_at MUST be refreshed on status change

### FR-08: Ticket Assignment (Support Agent Only)
- Support agents MUST be able to assign a ticket to themselves
- The assignee field stores the support agent's user ID
- A support agent MAY reassign to themselves (idempotent)
- updated_at MUST be refreshed on assignment change

### FR-09: Comment Creation
- Employees MUST be able to add user-visible comments to tickets they created
- Support agents MUST be able to add comments (user-visible or internal note) to any ticket
- Attempting to add a comment to a ticket the employee did not create MUST return HTTP 404

### FR-10: Comment Data Model
Each comment MUST include:
- id (UUID)
- ticket_id (FK to ticket)
- author_id (FK to user)
- body (text)
- is_internal (boolean — true = internal note, false = user-visible)
- created_at (timestamp)

### FR-11: Comment Visibility Rules
- User-visible comments (`is_internal = false`) are returned for both employees and support agents
- Internal notes (`is_internal = true`) are returned ONLY for support agents
- Employees MUST NOT receive internal notes in any API response

### FR-12: API Design
- All endpoints MUST follow REST conventions
- All request/response bodies MUST use JSON (`Content-Type: application/json`)
- HTTP status codes MUST be semantically appropriate (200, 201, 400, 401, 403, 404, 422, 429, 500)

---

## Non-Functional Requirements

### NFR-01: Technology Stack
- **Language**: Python 3.11+
- **Framework**: FastAPI
- **Database**: SQLite (via SQLAlchemy ORM with Alembic migrations)
- **Authentication**: JWT via `python-jose` or `PyJWT`
- **Password Hashing**: `passlib[bcrypt]`
- **Testing**: pytest + Hypothesis (property-based testing)
- **Runtime**: Docker + Docker Compose for local development

### NFR-02: Rate Limiting
- The API MUST enforce rate limiting per authenticated user (and per IP for unauthenticated endpoints)
- Recommended: `slowapi` (ASGI-compatible, built on `limits`)
- Exceeding the rate limit MUST return HTTP 429 Too Many Requests with a `Retry-After` header
- Default limits (configurable): 60 requests/minute per user for general endpoints

### NFR-03: Property-Based Testing (PBT — Full Enforcement)
- PBT framework: **Hypothesis** (Python)
- All 10 PBT rules (PBT-01 through PBT-10) are enforced as blocking constraints
- Property analysis is MANDATORY during Functional Design
- PBT tests MUST be included in the project's CI/CD pipeline
- Hypothesis MUST be included in project dependencies (`requirements.txt` or `pyproject.toml`)

### NFR-04: Security Requirements
- Security requirements will be sourced from **SD Elements** (replaces AIDLC security extension)
- An SD Elements project MUST be created and the survey MUST be answered before code generation
- All applicable SD Elements countermeasures MUST be incorporated into the implementation
- Post-implementation, all risk-relevant countermeasures MUST have completion status and comments set in SD Elements

### NFR-05: Database
- SQLite database file used for all environments
- Alembic migrations MUST be provided for schema management
- Seed data script MUST create at minimum: 2 users (1 employee, 1 support_agent), 3 sample tickets, 2 sample comments
- Database must persist across Docker container restarts via a volume mount

### NFR-06: Deployment
- Deployment target: on-premises server
- Service MUST be runnable via `docker-compose up` with no manual setup steps beyond `.env` configuration
- A `.env.example` file MUST be provided documenting all required environment variables

### NFR-07: Code Quality
- Code MUST follow PEP 8 conventions
- All endpoints MUST have input validation using Pydantic v2 models
- Errors MUST return structured JSON error responses, never raw stack traces
- Sensitive configuration (JWT secret, etc.) MUST be read from environment variables, never hardcoded

---

## Visibility Rules Summary

| Actor | Can See Own Tickets | Can See All Tickets | Sees User-Visible Comments | Sees Internal Notes |
|---|---|---|---|---|
| Employee | Yes | No | Yes (own tickets only) | No |
| Support Agent | Yes | Yes | Yes | Yes |

---

## API Endpoint Overview (Preliminary)

| Method | Path | Actor | Description |
|---|---|---|---|
| POST | /auth/login | Any | Authenticate and receive JWT |
| POST | /auth/register | Any | Register a new user |
| POST | /tickets | Employee | Create a ticket |
| GET | /tickets | Employee / Agent | List tickets (filtered by role) |
| GET | /tickets/{id} | Employee (own) / Agent (all) | Get ticket detail |
| PATCH | /tickets/{id}/status | Support Agent | Update ticket status |
| PATCH | /tickets/{id}/assign | Support Agent | Assign ticket to self |
| POST | /tickets/{id}/comments | Employee (own) / Agent (all) | Add comment |
| GET | /tickets/{id}/comments | Employee (own) / Agent (all) | List comments (filtered by role) |

---

## Assumptions

1. **User registration**: The spec does not define a registration endpoint; seed data will bootstrap users. A `/auth/register` endpoint will be included for completeness but not enforced as a core requirement.
2. **SQLite + Docker**: Since SQLite is file-based, Docker Compose will use a volume mount to persist the database file between container restarts.
3. **Single service**: The implementation is a monolithic FastAPI service (no microservices decomposition needed).
4. **No email notifications**: The spec does not mention notifications; none will be implemented.
5. **Pagination**: Not specified in the spec; ticket/comment list endpoints will include optional `skip`/`limit` query parameters.
