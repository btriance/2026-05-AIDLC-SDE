# Execution Plan — Support Ticket API

## Detailed Analysis Summary

### Change Impact Assessment
- **User-facing changes**: Yes — full REST API for employees and support agents
- **Structural changes**: Yes — new system built from scratch; FastAPI monolith with auth, business logic, data access layers
- **Data model changes**: Yes — three new entities (User, Ticket, Comment) with SQLite + Alembic migrations
- **API changes**: Yes — 9 new REST endpoints with role-based access control
- **NFR impact**: Yes — JWT auth, rate limiting, property-based testing, SD Elements security requirements

### Risk Assessment
- **Risk Level**: Medium
- **Rollback Complexity**: Easy (greenfield — no existing system to break)
- **Testing Complexity**: Moderate — role-based visibility rules, PBT full enforcement, SD Elements security requirements
- **Key Risks**:
  - SD Elements countermeasures may require design decisions not yet visible
  - PBT full enforcement (Hypothesis) adds test implementation complexity
  - SQLite + Docker volume persistence needs care to avoid data loss on container recreation

---

## Workflow Visualization

```
INCEPTION PHASE
---------------
[COMPLETED] Workspace Detection
[COMPLETED] Requirements Analysis
[SKIPPED]   Reverse Engineering (greenfield)
[SKIPPED]   User Stories (spec is clear; user approved without stories)
[IN PROGRESS] Workflow Planning
[EXECUTE]   Application Design
[EXECUTE]   Units Generation (2 units)

CONSTRUCTION PHASE — Per-Unit Loop (x2)
-----------------------------------------
Unit 1 — Foundation (Auth + Data Layer):
  [EXECUTE]   Functional Design
  [EXECUTE]   NFR Requirements (incl. SD Elements survey)
  [EXECUTE]   NFR Design
  [EXECUTE]   Infrastructure Design
  [EXECUTE]   Code Generation

Unit 2 — Ticket & Comment API:
  [EXECUTE]   Functional Design
  [EXECUTE]   NFR Requirements
  [EXECUTE]   NFR Design
  [EXECUTE]   Infrastructure Design
  [EXECUTE]   Code Generation

[EXECUTE]   Build and Test (after all units)

OPERATIONS PHASE
-----------------
[PLACEHOLDER] Operations
```

---

## Phases to Execute

### INCEPTION PHASE
- [x] Workspace Detection — COMPLETED
- [x] Requirements Analysis — COMPLETED
- [ ] Reverse Engineering — SKIPPED (greenfield project, no existing code)
- [ ] User Stories — SKIPPED (spec is precise with well-defined roles; user proceeded without stories)
- [x] Workflow Planning — IN PROGRESS
- [ ] Application Design — **EXECUTE**
  - **Rationale**: New service from scratch requires component identification, service layer design, and API contract definition before coding begins
- [ ] Units Generation — **EXECUTE**
  - **Rationale**: The system decomposes cleanly into 2 units: Foundation (auth + data layer) and Business API (tickets + comments). Each unit has distinct models and concerns; sequential implementation avoids dependency issues.

### CONSTRUCTION PHASE — Unit 1: Foundation

- [ ] Functional Design — **EXECUTE**
  - **Rationale**: New data models (User, Ticket, Comment), database schema, and auth business logic require detailed design including PBT property identification (PBT-01)
- [ ] NFR Requirements — **EXECUTE**
  - **Rationale**: SD Elements project must be created and surveyed here to obtain security requirements before code generation. Also covers PBT framework selection (Hypothesis) and rate limiting strategy.
- [ ] NFR Design — **EXECUTE**
  - **Rationale**: JWT middleware design, password hashing strategy, and rate limiting patterns need explicit design
- [ ] Infrastructure Design — **EXECUTE**
  - **Rationale**: Docker Compose setup, SQLite volume persistence, environment configuration, and Alembic migration strategy need specification
- [ ] Code Generation — **EXECUTE** (always)

### CONSTRUCTION PHASE — Unit 2: Ticket & Comment API

- [ ] Functional Design — **EXECUTE**
  - **Rationale**: Complex visibility rules (employee vs agent, internal notes), status transition logic, and assignment rules require explicit design with PBT property identification
- [ ] NFR Requirements — **EXECUTE**
  - **Rationale**: Apply SD Elements countermeasures to ticket/comment endpoints; rate limiting endpoint-level configuration
- [ ] NFR Design — **EXECUTE**
  - **Rationale**: Role enforcement middleware patterns, visibility filtering logic, PBT generators for domain types
- [ ] Infrastructure Design — **EXECUTE**
  - **Rationale**: Endpoint routing, middleware ordering, database query optimization patterns
- [ ] Code Generation — **EXECUTE** (always)

### CONSTRUCTION PHASE — Post-Units
- [ ] Build and Test — **EXECUTE** (always)

### OPERATIONS PHASE
- [ ] Operations — PLACEHOLDER

---

## SD Elements Integration Points

| Stage | SD Elements Action |
|---|---|
| Unit 1 — NFR Requirements | Create SD Elements project + answer survey + retrieve countermeasures |
| Unit 1 — NFR Design | Incorporate security countermeasures into design |
| Unit 1 — Code Generation | Implement security countermeasures in foundation code |
| Unit 2 — NFR Requirements | Apply remaining countermeasures to ticket/comment layer |
| Unit 2 — Code Generation | Implement remaining countermeasures |
| Post Code Generation | Update countermeasure completion status + add comments in SD Elements |

---

## Units of Work

### Unit 1: Foundation
**Scope**: Data models, database setup, Alembic migrations, seed data, user authentication (JWT login/register), middleware, project structure
**Dependencies**: None
**Key Concerns**: Secure password hashing, JWT secret management, SQLite schema design

### Unit 2: Ticket & Comment API
**Scope**: Ticket CRUD endpoints, status/assignment management, comment system, visibility filtering, rate limiting
**Dependencies**: Unit 1 (data models, auth middleware)
**Key Concerns**: Role-based visibility rules, internal note filtering, idempotency of assignment

---

## Success Criteria
- **Primary Goal**: Working FastAPI backend service for internal support ticket management
- **Key Deliverables**:
  - Fully functional REST API (9+ endpoints)
  - Role-based access control (employee / support_agent)
  - SQLite schema + Alembic migrations + seed data
  - Docker Compose local development setup
  - JWT authentication with rate limiting
  - Comprehensive tests (example-based + Hypothesis PBT)
  - SD Elements security countermeasures incorporated and tracked
- **Quality Gates**:
  - All PBT rules (PBT-01 through PBT-10) satisfied
  - All applicable SD Elements countermeasures addressed
  - All endpoints return correct HTTP status codes and JSON bodies
  - Visibility rules enforced (employees cannot see other users' tickets or internal notes)
