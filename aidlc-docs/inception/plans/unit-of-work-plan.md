# Unit of Work Plan — Support Ticket API

## Assessment of Question Categories

All decomposition question categories were evaluated against the existing context (requirements, execution plan, application design). No user input is required — rationale below:

| Category | Status | Rationale |
|---|---|---|
| Story Grouping | N/A — no user stories | Functional requirements used for requirement-to-unit mapping instead |
| Dependencies | Pre-determined | Unit 1 (Foundation) must precede Unit 2 (Business API); established in execution plan |
| Team Alignment | N/A | Single developer, single monolith; no team boundaries needed |
| Technical Considerations | N/A | Identical deployment model (Docker Compose, SQLite) for both units |
| Business Domain | Pre-determined | Auth/Foundation vs Tickets/Comments; clear from requirements and application design |
| Code Organization | Pre-determined | Shared layer-driven monolith directory defined in application-design.md |

## Unit Decomposition Plan Checklist

- [x] Assess question categories (above)
- [x] Generate unit-of-work.md
- [x] Generate unit-of-work-dependency.md
- [x] Generate unit-of-work-story-map.md (requirement-to-unit mapping)
- [x] Validate unit boundaries
- [x] Verify all functional requirements are covered

## Units Defined

### Unit 1: Foundation
**Scope**: Project scaffolding, data models, database setup, migrations, seed data, configuration, authentication endpoints, core middleware setup.
**Key Components**: app/models/, app/schemas/auth.py, app/repositories/user_repository.py, app/services/auth_service.py, app/routers/auth.py, app/dependencies/auth.py, app/database.py, app/config.py, app/main.py, alembic/, seed.py

### Unit 2: Ticket & Comment API
**Scope**: All ticket and comment endpoints, visibility filtering, status/assignment management, rate limiting per-route, complete test suite (example-based + Hypothesis PBT).
**Key Components**: app/models/ (tickets, comments already defined in Unit 1), app/repositories/ticket_repository.py, app/repositories/comment_repository.py, app/services/ticket_service.py, app/services/comment_service.py, app/routers/tickets.py, app/routers/comments.py, app/schemas/ticket.py, app/schemas/comment.py, tests/
**Dependencies**: Requires Unit 1 complete (User model, auth dependency, get_db, config)
