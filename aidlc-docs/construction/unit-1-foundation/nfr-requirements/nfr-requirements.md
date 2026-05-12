# NFR Requirements — UNIT-1: Foundation

## Security Source
**SD Elements Project**: Support Ticket API (ID: 452)  
**URL**: https://sc-brandon.sdelements.com/bunits/ai-experiments/support-ticket-api/support-ticket-api/  
**Risk-Relevant Countermeasures**: 317 total (62 Requirements-phase, 36 Development-phase, rest in Testing/Deployment phases)

Security NFRs below are derived exclusively from SD Elements countermeasures. AIDLC security baseline is disabled for this project.

---

## Performance NFRs

### PERF-01: Response Time
- Auth endpoints (`/auth/login`, `/auth/register`): p99 < 500ms (bcrypt hashing adds ~100–200ms; acceptable for interactive use)
- All other endpoints: p99 < 200ms
- **Rationale**: Internal employee tool with no contractual SLA. Targets set for acceptable interactive experience.

### PERF-02: Database Connection Management
- SQLAlchemy session lifecycle: one session per request, closed in `finally` block via dependency injection.
- No connection pooling needed for SQLite single-host deployment.
- **SD Elements ref**: T375 (Release resources when no longer needed, priority 6)

### PERF-03: Request Size Limits
- Maximum request body: 1 MB (FastAPI/uvicorn default; sufficient for ticket/comment payloads)
- Maximum URL length: 2000 characters
- **SD Elements ref**: T536 (Restrict incoming message sizes, priority 8), T35 (Fine-tune HTTP server settings, priority 9)

---

## Scalability NFRs

### SCALE-01: Single-Host Design
- Single Docker container, single SQLite database file on Docker volume.
- No horizontal scaling in scope. SQLite's write serialization is acceptable for expected internal user count.
- Migration path to PostgreSQL is possible via SQLAlchemy abstraction if needed in future.

### SCALE-02: Pagination
- All list endpoints (`GET /tickets`, `GET /tickets/{id}/comments`) MUST support `skip`/`limit` query parameters.
- Default limit: 20 results. Maximum limit: 100 results per request.
- **SD Elements ref**: T2600 (Control result set size from queries, priority 7), T2609 (Verify result set size, priority 7)

---

## Availability NFRs

### AVAIL-01: Container Restart Policy
- Docker Compose `restart: on-failure:5` for the application container.
- **SD Elements ref**: T1207 (on-failure restart policy set to 5, priority 8)

### AVAIL-02: Database Persistence
- SQLite database file mounted as Docker volume: `./data:/app/data`
- Container replacement does not cause data loss.

---

## Security NFRs — SD Elements Countermeasures

The following countermeasures from SD Elements project 452 are **directly applicable to Unit 1 code implementation**. They are grouped by theme and assigned to the appropriate implementation layer.

### SEC-AUTH: Authentication & Session Management

#### SEC-AUTH-01 (T1919, Priority 9): Secure JWT Implementation
Use JWT with HMAC signing only. Algorithm: **HS256** (HMAC-SHA256). Required claims: `sub` (user ID string), `role`, `exp` (UTC Unix timestamp). JWT secret key loaded from environment variable (`JWT_SECRET_KEY`) — never hardcoded. Token lifetime: configurable via `JWT_EXPIRE_MINUTES` (default 60, no plaintext default for the secret).

**Implements**: BR-AUTH-03, BR-AUTH-04  
**Layer**: `app/services/auth_service.py`

#### SEC-AUTH-02 (T5, Priority 5 + T4, Priority 5): Password Minimum Standards
Passwords must meet **NIST SP 800-63B** minimum standards:
- Minimum length: **8 characters**
- Maximum length: **128 characters**
- No mandatory complexity rules (NIST discourages forced complexity for user-selected passwords)
- Must not be empty
- Must not be the literal string `"password"` or the username itself (context-specific word restriction)

This resolves BR-AUTH-05 (previously deferred to SD Elements). Implement in `UserCreate` Pydantic schema using `@validator`.

**Layer**: `app/schemas/user.py`

#### SEC-AUTH-03 (T7, Priority 6): Salt and Hash Stored Passwords
Use **bcrypt** (via `passlib[bcrypt]`) with work factor of at least 12 rounds. Passlib handles per-user unique salt generation automatically. Never store plaintext passwords.

**Implements**: BR-AUTH-02  
**Layer**: `app/services/auth_service.py`

#### SEC-AUTH-04 (T8 + T517, Priority 5/6): Consistent Auth Failure Messages & Anti-Enumeration
- Login failures (wrong username OR wrong password): identical response `{"detail": "Incorrect username or password"}` — HTTP 401
- Registration: if username already taken → HTTP 409 `{"detail": "Username already registered"}` (acceptable — does not reveal password information)
- Never reveal whether a username exists via timing differences — both code paths must complete constant-time password verification using `passlib.verify` (which runs bcrypt even on a dummy hash when user is not found)

**Implements**: BR-AUTH-07  
**Layer**: `app/services/auth_service.py`

#### SEC-AUTH-05 (T20, Priority 9): Session ID Uniqueness
JWT tokens are stateless; no server-side session store. Each login generates a new, cryptographically unique token. UUID4 user IDs serve as the principal identifier (`sub` claim). No session fixation risk in stateless JWT model.

**Layer**: `app/services/auth_service.py`

#### SEC-AUTH-06 (T25, Priority 3 + T24, Priority 3): Session Timeouts
- Absolute timeout: `JWT_EXPIRE_MINUTES` (default 60 minutes). JWT `exp` claim enforced on every request.
- No idle timeout (stateless JWT cannot track activity). Absolute timeout is the sole expiry mechanism.
- Expired tokens: HTTP 401 `{"detail": "Token has expired"}`

**Implements**: BR-AUTH-04  
**Layer**: `app/services/auth_service.py`, `app/dependencies/auth.py`

#### SEC-AUTH-07 (T73, Priority 5): Random Delay on Auth Failure
`AuthService.authenticate_user()` must call `passlib.verify` on a dummy hash even when the username does not exist. This provides timing uniformity — bcrypt's constant work factor serves as the delay. No additional artificial delay needed.

**Layer**: `app/services/auth_service.py`

#### SEC-AUTH-08 (T70 + T6, Priority 8/5): Auth Throttling
Rate limiting via slowapi provides throttling at the route level:
- `POST /auth/login`: `@limiter.limit("10/minute")` per IP
- `POST /auth/register`: `@limiter.limit("5/minute")` per IP

Exceeding limits → HTTP 429 Too Many Requests. This mitigates brute-force attacks without implementing account lockout (which can cause denial of service for legitimate users in an internal tool context).

**Layer**: `app/routers/auth.py`

---

### SEC-INPUT: Input Validation & Injection Prevention

#### SEC-INPUT-01 (T38, Priority 10): Parameterized SQL Queries
All database access via SQLAlchemy ORM. ORM generates parameterized queries automatically — no raw SQL string concatenation permitted. If raw SQL is ever needed, use `text()` with bound parameters only.

**Layer**: `app/repositories/*.py`

#### SEC-INPUT-02 (T31, Priority 5): Validate All Input
All request bodies validated via Pydantic schemas. Field constraints enforced at schema level:
- String fields: `min_length`, `max_length` validators
- Enum fields: strict enum validation (FastAPI rejects invalid enum values with HTTP 422)
- UUID fields: Pydantic `UUID` type (rejects malformed IDs with HTTP 422)
- No raw `dict` or `Any` typed fields in request schemas

**Layer**: `app/schemas/*.py`

#### SEC-INPUT-03 (T34, Priority 5): Reject Malformed Characters
Pydantic's string validation rejects null bytes by default. For ticket/comment body fields, add `.strip()` normalization. Do not allow strings that are pure whitespace (enforce `min_length=1` after stripping).

**Layer**: `app/schemas/ticket.py`, `app/schemas/comment.py`

#### SEC-INPUT-04 (T1148, Priority 6): JSON Validation
FastAPI automatically validates JSON request bodies against Pydantic schemas. Malformed JSON returns HTTP 422. No additional JSON schema validation required.

**Layer**: FastAPI (automatic)

#### SEC-INPUT-05 (T74, Priority 5): HTTP Parameter Pollution
FastAPI parses query parameters into typed Python objects via Pydantic. Duplicate parameter names are handled by FastAPI's query parameter model — only the last value is used, which is safe. No additional mitigation needed.

**Layer**: FastAPI (automatic)

#### SEC-INPUT-06 (T536, Priority 8): Incoming Message Size Limits
Configure uvicorn/FastAPI to limit request body size. Set via middleware or uvicorn `--limit-max-requests`. Maximum body: 1 MB. Requests exceeding this limit: HTTP 413.

**Layer**: `app/main.py` (middleware or startup config)

---

### SEC-AUTHZ: Authorization & Access Control

#### SEC-AUTHZ-01 (T338 + T184, Priority 7/9): RBAC Enforcement
All endpoints protected by `Depends(get_current_user)`. Agent-only operations additionally guarded by `Depends(require_agent)`. No endpoint accessible without a valid JWT except `/auth/login` and `/auth/register`.

**Layer**: `app/dependencies/auth.py`, all routers

#### SEC-AUTHZ-02 (T378, Priority 8): Object-Level Authorization
`TicketService.get_ticket()` must verify ticket ownership (employee) or agent role before returning data. Ownership failure returns HTTP 404 (not 403) to prevent ticket ID enumeration.

`CommentService.list_comments()` filters internal notes based on caller role — employees receive `include_internal=False`.

**Implements**: FR-06, FR-11  
**Layer**: `app/services/ticket_service.py`, `app/services/comment_service.py`

#### SEC-AUTHZ-03 (T2598, Priority 8): Query-Level Access Control
`CommentRepository.find_by_ticket(include_internal: bool)` enforces visibility at the database query level, not at the application layer. When `include_internal=False`, the WHERE clause excludes `is_internal=True` rows.

**Layer**: `app/repositories/comment_repository.py`

#### SEC-AUTHZ-04 (T50, Priority 8): Indirect Object References
All entity IDs are UUID4, generated server-side. UUIDs are unguessable, providing IDOR defense-in-depth. Authorization checks remain mandatory regardless of UUID opacity.

**Implements**: BR-DATA-01  
**Layer**: ORM models, `app/repositories/*.py`

---

### SEC-CRYPT: Cryptography

#### SEC-CRYPT-01 (T59, Priority 8): Use Standard Crypto Libraries
- Password hashing: `passlib[bcrypt]` — never implement custom hashing
- JWT: `python-jose[cryptography]` — never implement custom JWT encoding
- UUIDs: `uuid.uuid4()` (Python stdlib) — uses OS CSPRNG

**Layer**: `app/services/auth_service.py`

#### SEC-CRYPT-02 (T151, Priority 7): Cryptographically Secure Random Numbers
- UUID4 generation: `uuid.uuid4()` uses `os.urandom()` (CSPRNG-backed)
- bcrypt salt generation: handled internally by passlib using `os.urandom()`
- JWT secret key: must be generated with sufficient entropy (minimum 32 random bytes, base64-encoded)

**Layer**: `app/models/*.py`, `app/services/auth_service.py`

#### SEC-CRYPT-03 (T60, Priority 8): Approved Crypto Algorithms
- Symmetric signing: HMAC-SHA256 (HS256) for JWT
- Password hashing: bcrypt with work factor ≥ 12
- Do not use MD5, SHA-1, DES, or any export-grade cipher

**Layer**: `app/services/auth_service.py`

---

### SEC-SECRETS: Secret Management

#### SEC-SECRETS-01 (T76, Priority 10): No Hardcoded Secrets
`JWT_SECRET_KEY` MUST NOT have a default value. `pydantic-settings` config must raise a `ValidationError` at startup if `JWT_SECRET_KEY` is missing from environment. No secrets in source code, Dockerfiles, or version-controlled `.env` files.

**SD Elements ref also**: T1186 (Do not store secrets in Dockerfiles, priority 10)  
**Layer**: `app/core/config.py`

#### SEC-SECRETS-02 (T2599, Priority 9): Connection String Protection
SQLite database URL constructed from environment variable `DATABASE_URL`. Not hardcoded. Not logged. Not exposed in API responses or error messages.

**Layer**: `app/core/config.py`, `app/database.py`

---

### SEC-API: API Security

#### SEC-API-01 (T284 + T281 + T285, Priority 7/8/6): Secure Access Token Handling
- JWT tokens returned in login response body (JSON), not in URL parameters
- Clients send tokens via `Authorization: Bearer <token>` header
- Tokens never logged — log user ID only
- Tokens expire after `JWT_EXPIRE_MINUTES` minutes
- No token revocation mechanism (stateless; acceptable for internal tool)
- Token minimum entropy: HS256 with 256-bit secret key satisfies minimum 128-bit requirement

**Layer**: `app/routers/auth.py`, `app/dependencies/auth.py`

#### SEC-API-02 (T2139, Priority 7): Prevent API Information Exposure
- Response schemas defined explicitly via Pydantic `response_model` — never return raw ORM objects
- `hashed_password` field MUST NEVER appear in any response schema
- Error responses: generic messages only (no stack traces, file paths, or internal details in production)
- `User` response schema: `id`, `username`, `role`, `created_at` only

**Layer**: `app/schemas/*.py`, all routers

#### SEC-API-03 (T219, Priority 6): No Confidential Data in URLs
JWT tokens passed in `Authorization` header only. No tokens, passwords, or sensitive values in URL query parameters or path segments.

**Layer**: `app/routers/auth.py`

#### SEC-API-04 (T1873, Priority 5): Suppress Server Headers
Configure FastAPI/uvicorn to not expose `Server:` header with version information. Set `server_header=False` in uvicorn config.

**Layer**: `app/main.py`

#### SEC-API-05 (T65, Priority 6): Restrict HTTP Verbs
FastAPI routes are defined per-verb; unregistered method/path combinations return HTTP 405 automatically. No additional configuration needed.

**Layer**: FastAPI (automatic)

---

### SEC-LOGGING: Logging & Monitoring

#### SEC-LOG-01 (T45, Priority 5): Log Security Events
Log the following events at INFO or WARNING level:
- Successful login (user ID, timestamp)
- Failed login (reason: "user not found" or "wrong password" mapped to same log message to avoid enumeration — log user ID attempt only)
- Registration (user ID, role)
- Token validation failures (expired, invalid signature, missing claims)
- Authorization failures (user ID, resource attempted)
- Rate limit violations (IP, endpoint)

**Layer**: `app/services/auth_service.py`, `app/dependencies/auth.py`

#### SEC-LOG-02 (T46, Priority 4): Never Log Confidential Data
- NEVER log passwords (plaintext or hashed)
- NEVER log full JWT token values
- Log user ID (UUID) only, not usernames, in security event logs
- Ticket/comment body content: do not log in security logs

**Layer**: All service and dependency files

#### SEC-LOG-03 (T71, Priority 3): Audit Log Format
Log entries MUST include: timestamp (UTC ISO 8601), event type, user ID (if authenticated), source IP (via FastAPI request), HTTP method, path, response status code. Use Python `logging` module with structured format.

**Layer**: `app/main.py` (request logging middleware or uvicorn access log)

---

### SEC-QUALITY: Code Quality & Supply Chain

#### SEC-QUALITY-01 (T186, Priority 10): Update Third-Party Libraries
All dependencies pinned in `requirements.txt` with exact versions. Regular security updates required. Use `pip-audit` or `safety` in CI pipeline to detect known CVEs.

**Layer**: `requirements.txt`

#### SEC-QUALITY-02 (T49, Priority 7): Remove Debug Code
No `DEBUG=True` in production config. No hardcoded debug endpoints. Pydantic `Config.env_file` only loads `.env` in development; production reads from environment variables directly.

**Layer**: `app/core/config.py`

#### SEC-QUALITY-03 (T159, Priority 5): Secure Error Handling
FastAPI exception handlers return generic error messages. No stack traces in responses. Unhandled exceptions caught by global handler → HTTP 500 with `{"detail": "Internal server error"}`. Detailed errors logged server-side only.

**Layer**: `app/main.py` (exception handlers)

---

## Reliability NFRs

### REL-01: Database Transactions
All multi-step database operations wrapped in SQLAlchemy session transactions. Session committed on success, rolled back on exception. Session always closed in `finally` via `get_db()` generator.

### REL-02: Foreign Key Enforcement
SQLite foreign key enforcement enabled via `PRAGMA foreign_keys = ON` on every connection (SQLAlchemy event listener). Prevents orphaned records.

**Implements**: BR-DATA-04

---

## Maintainability NFRs

### MAINT-01: Property-Based Testing
All components must satisfy Hypothesis PBT rules PBT-01 through PBT-10 (full enforcement). 11 PBT properties identified in functional design (PBT-U1-01 through PBT-U1-11) must be implemented in test suite.

### MAINT-02: Type Safety
All function signatures use Python type hints. Pydantic models for all request/response schemas. SQLAlchemy models typed with column declarations.

### MAINT-03: Dependency Versions
All dependencies pinned in `requirements.txt`. `requirements-dev.txt` for test dependencies (hypothesis, pytest, pytest-asyncio, httpx).

---

## PBT Extension Compliance (PBT-01 through PBT-10)

NFR requirements do not add new PBT properties beyond those identified in Functional Design. The 11 identified properties (PBT-U1-01 through PBT-U1-11) cover all algorithmic components in UNIT-1. All NFR security implementations (bcrypt, JWT) have corresponding PBT properties already defined.

**Status**: PBT-01 compliant ✅ (all components analyzed, properties documented)  
All PBT rules remain enforced for Code Generation stage.

---

## SD Elements CM Coverage Summary

| Phase | Total CMs | Unit 1 Applicable | Addressed In |
|---|---|---|---|
| Requirements | 62 | ~25 | This document (code requirements) |
| Architecture & Design | 6 | 3 (T15, T4750, T633) | NFR Design |
| Development | 36 | ~20 | Code Generation |
| Testing | ~47 | ~15 | Build and Test |
| Deployment | ~29 | ~10 | Infrastructure Design |
| **Total** | **~180** (first page) | **—** | **—** |

Note: 317 total CMs exist. All Testing and Deployment-phase CMs will be tracked and addressed in their respective stages. Post code-generation, all 317 CMs will have completion status and comments set in SD Elements.
