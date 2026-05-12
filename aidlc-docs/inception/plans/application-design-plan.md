# Application Design Plan — Support Ticket API

## Design Plan Checklist

- [x] Answer clarifying design questions
- [x] Generate components.md
- [x] Generate component-methods.md
- [x] Generate services.md
- [x] Generate component-dependency.md
- [x] Generate application-design.md (consolidated)
- [x] Validate design completeness

---

## Clarifying Design Questions

Please answer each question by filling in the letter choice after the `[Answer]:` tag.

---

## Question 1
How should the FastAPI project be structured?

A) Domain-driven modules — separate packages per domain (e.g., `app/auth/`, `app/tickets/`, `app/comments/`) each containing their own routes, schemas, and models
B) Layer-driven structure — separate packages per layer (e.g., `app/routers/`, `app/models/`, `app/schemas/`) with all domains mixed together per layer
C) Other (please describe after [Answer]: tag below)

[Answer]: B

---

## Question 2
What database access pattern should be used between route handlers and the database?

A) Repository pattern — dedicated repository classes (e.g., `TicketRepository`) encapsulate all database queries; route handlers call repositories through a service layer
B) Service + direct ORM — a service layer orchestrates business logic using SQLAlchemy ORM queries inline (no separate repository classes)
C) Thin routes — route handlers call SQLAlchemy ORM directly with minimal service layer abstraction
D) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Question 3
How should the authentication/authorization middleware be applied to routes?

A) FastAPI dependency injection — every protected route declares `current_user: User = Depends(get_current_user)` and role checks are inline in each route handler
B) Middleware layer — a single ASGI middleware intercepts all requests and injects user context; route handlers receive pre-authenticated user from request state
C) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Question 4
How should rate limiting be applied?

A) Per-route decorator — `@limiter.limit("60/minute")` applied individually to each endpoint, allowing different limits per route
B) Global middleware — a single rate limit applied uniformly to all API endpoints; simpler configuration
C) Other (please describe after [Answer]: tag below)

[Answer]: A

---
