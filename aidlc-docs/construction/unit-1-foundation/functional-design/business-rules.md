# Business Rules — UNIT-1: Foundation

## Authentication Business Rules

### BR-AUTH-01: Username Uniqueness
- **Rule**: Every username must be unique across the system (case-sensitive).
- **Violation response**: HTTP 409 Conflict `{"detail": "Username already registered"}`
- **Enforcement**: DB unique constraint + service-level check before insert.

### BR-AUTH-02: Password Storage
- **Rule**: Passwords MUST NEVER be stored in plaintext. Only bcrypt hashes are persisted.
- **Enforcement**: `AuthService.hash_password()` called before any `UserRepository.create()`.
- **Invariant**: `User.hashed_password` never equals the original plaintext string.

### BR-AUTH-03: JWT Claims
- **Rule**: Every issued JWT MUST contain `sub` (user ID as string), `role`, and `exp` (expiry timestamp).
- **Enforcement**: `AuthService.create_access_token()` always includes all three claims.
- **Violation on decode**: Missing claims → HTTP 401.

### BR-AUTH-04: Token Expiry
- **Rule**: JWTs expire after `JWT_EXPIRE_MINUTES` minutes (default: 60). Expired tokens MUST be rejected.
- **Response for expired tokens**: HTTP 401 `{"detail": "Token has expired"}`.
- **Enforcement**: python-jose validates `exp` claim automatically on decode.

### BR-AUTH-05: Password Complexity
- **Rule**: **DEFERRED TO SD ELEMENTS**. Password complexity requirements will be defined by SD Elements security countermeasures retrieved during NFR Requirements stage.
- **Current placeholder**: Accept any non-empty string (minimum 1 character) until SD Elements guidance is obtained.
- **Note**: The Pydantic schema will be updated to enforce SD Elements password rules once they are known.

### BR-AUTH-06: Registration Role Restriction
- **Rule**: The `/auth/register` endpoint accepts any valid role value (`employee` or `support_agent`). No role is restricted from self-registration.
- **Rationale**: Internal tool with trusted users; agent accounts do not need admin-only creation.
- **Valid values**: `employee`, `support_agent` — anything else → HTTP 422.

### BR-AUTH-07: Authentication Error Uniformity
- **Rule**: Login failures for "user not found" and "wrong password" MUST return the same HTTP 401 response body to prevent username enumeration attacks.
- **Correct**: `{"detail": "Incorrect username or password"}` for both cases.
- **Incorrect**: Different messages for missing user vs wrong password.

### BR-AUTH-08: Token Validation Completeness
- **Rule**: `get_current_user` MUST perform ALL of: JWT signature validation, expiry check, claim extraction, AND live DB user load. A valid JWT for a deleted user MUST return HTTP 401.
- **Enforcement**: DB lookup always performed even if JWT is cryptographically valid.

---

## Data Integrity Rules

### BR-DATA-01: UUID Generation
- **Rule**: All entity IDs (User.id, Ticket.id, Comment.id) MUST be server-generated UUID4 values. Client-supplied IDs are never accepted.
- **Enforcement**: Default value in ORM model (`default=uuid.uuid4`).

### BR-DATA-02: Timestamp Consistency
- **Rule**: All `created_at` and `updated_at` fields MUST be UTC datetime values. No naive datetimes without timezone context.
- **Enforcement**: `datetime.utcnow()` or SQLAlchemy `func.now()` at the ORM layer.

### BR-DATA-03: Immutable Fields
- **Rule**: Once set, the following fields MUST NOT be changed: `User.id`, `User.username`, `User.role`, `User.created_at`, `Ticket.id`, `Ticket.creator_id`, `Ticket.created_at`, `Comment.id`, `Comment.ticket_id`, `Comment.author_id`, `Comment.created_at`.
- **Enforcement**: No update methods for these fields in repositories.

### BR-DATA-04: Foreign Key Integrity
- **Rule**: SQLite foreign key enforcement MUST be enabled (`PRAGMA foreign_keys = ON`) to prevent orphaned records.
- **Enforcement**: SQLAlchemy event listener on connection or `create_engine` args.

---

## Testable Properties — PBT-01 Identification

Per PBT rule PBT-01, all components in UNIT-1 have been analyzed for testable properties:

### AuthService — Password Hashing

| Property ID | Category | Description | Test Shape |
|---|---|---|---|
| PBT-U1-01 | Round-trip | Verify round-trips hash correctly | `verify_password(pwd, hash_password(pwd)) == True` for all valid `pwd` |
| PBT-U1-02 | Invariant | Hashed output is never plaintext | `hash_password(pwd) != pwd` for all `pwd` |
| PBT-U1-03 | Invariant | Wrong password always fails verification | `verify_password(wrong, hash_password(correct)) == False` when `wrong != correct` |
| PBT-U1-04 | Invariant | Salt uniqueness — two hashes of same input differ | `hash_password(pwd) != hash_password(pwd)` with high probability (bcrypt non-deterministic) |

### AuthService — JWT Token

| Property ID | Category | Description | Test Shape |
|---|---|---|---|
| PBT-U1-05 | Round-trip | User ID survives token round-trip | `verify_token(create_access_token(user)).user_id == user.id` |
| PBT-U1-06 | Round-trip | Role survives token round-trip | `verify_token(create_access_token(user)).role == user.role` |
| PBT-U1-07 | Invariant | Expired tokens always rejected | token with `exp < now` → always raises 401 |
| PBT-U1-08 | Invariant | Tampered tokens always rejected | modifying any byte of token payload → always raises 401 |

### UserRepository

| Property ID | Category | Description | Test Shape |
|---|---|---|---|
| PBT-U1-09 | Round-trip | DB write/read round-trip preserves all fields | `find_by_id(db, create(db, ...).id)` returns identical User |
| PBT-U1-10 | Invariant | Username uniqueness always enforced | creating two users with same username → second always raises IntegrityError |

### Stateful Testing (PBT-06)

UNIT-1 has one stateful component: the User table.

| Property ID | Category | Description |
|---|---|---|
| PBT-U1-11 | Stateful | Random sequence of register operations → usernames remain unique after each step |

**All components have identifiable properties. No component marked "No PBT properties".**

---

## PBT Compliance Summary (PBT-01)

- **AuthService**: 8 properties identified across Round-trip and Invariant categories ✅
- **UserRepository**: 2 properties identified (Round-trip, Invariant) ✅
- **Stateful (User table)**: 1 stateful property identified ✅
- **Domain entities (models)**: No algorithmic logic — PBT not applicable; marked N/A ✅
- **Configuration (Settings)**: No business logic — PBT not applicable; marked N/A ✅

All properties documented and will be carried forward into Code Generation (PBT-01 compliance confirmed for UNIT-1 Functional Design stage).
