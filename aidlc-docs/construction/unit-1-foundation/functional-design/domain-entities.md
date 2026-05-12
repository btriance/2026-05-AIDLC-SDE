# Domain Entities — UNIT-1: Foundation

## Entity: User

**Purpose**: Represents a system principal — either an employee raising tickets or a support agent managing them.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID4 | Primary key, not null, immutable | Generated server-side on creation |
| `username` | String | Not null, unique, 1–50 chars, strip whitespace | Case-sensitive; uniqueness enforced at DB level |
| `hashed_password` | String | Not null | bcrypt hash; plaintext NEVER stored |
| `role` | Enum | Not null, values: `employee` \| `support_agent` | Determines access scope system-wide |
| `created_at` | DateTime | Not null, UTC, set on insert | Immutable after creation |

**Relationships**:
- One User → Many Tickets (as `creator`)
- One User → Many Tickets (as `assignee`, nullable)
- One User → Many Comments (as `author`)

**Enum: UserRole**
```
employee       — can create and view own tickets; add visible comments
support_agent  — can view/manage all tickets; add internal notes
```

---

## Entity: Ticket

**Purpose**: The core work item in the support system. Created by employees, managed by support agents.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID4 | Primary key, not null, immutable | Generated server-side on creation |
| `title` | String | Not null, 1–200 chars, strip whitespace | Human-readable summary |
| `description` | Text | Not null, 1–5000 chars | Detailed description of the issue |
| `severity` | Enum | Not null, values: `low` \| `medium` \| `high` | Set by creator at creation; not changed post-creation |
| `status` | Enum | Not null, default `open` | Only support agents may change; valid transitions defined in UNIT-2 |
| `creator_id` | UUID4 (FK→User) | Not null, immutable | Set at creation; never changes |
| `assignee_id` | UUID4 (FK→User) | Nullable | Null by default; only agents may set |
| `created_at` | DateTime | Not null, UTC, set on insert | Immutable after creation |
| `updated_at` | DateTime | Not null, UTC, set on insert + update | Refreshed on any field change |

**Relationships**:
- Many Tickets → One User (creator)
- Many Tickets → One User (assignee, nullable)
- One Ticket → Many Comments

**Enum: Severity**
```
low     — minor issue, no time pressure
medium  — moderate impact, should be addressed soon
high    — significant impact, urgent attention needed
```

**Enum: TicketStatus**
```
open         — newly created, not yet assigned or worked
in_progress  — being actively worked by an agent
resolved     — issue resolved; awaiting employee confirmation or auto-close
closed       — fully closed; no further action
```

---

## Entity: Comment

**Purpose**: A message attached to a ticket. May be user-visible or an internal agent note.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | UUID4 | Primary key, not null, immutable | Generated server-side |
| `ticket_id` | UUID4 (FK→Ticket) | Not null, immutable | The ticket this comment belongs to |
| `author_id` | UUID4 (FK→User) | Not null, immutable | The user who wrote the comment |
| `body` | Text | Not null, 1–5000 chars | Comment content |
| `is_internal` | Boolean | Not null, default `False` | `True` = visible to agents only; `False` = visible to all |
| `created_at` | DateTime | Not null, UTC, set on insert | Immutable after creation |

**Relationships**:
- Many Comments → One Ticket
- Many Comments → One User (author)

**Visibility Rule**:
- `is_internal = False` → returned for both employees and agents
- `is_internal = True` → returned **only** for `support_agent` role
- Employees may only create comments with `is_internal = False` (enforced in service layer, not DB)

---

## Entity Relationship Summary

```
User (1) ----< Ticket (creator_id)
User (1) ----< Ticket (assignee_id, nullable)
User (1) ----< Comment (author_id)
Ticket (1) ----< Comment (ticket_id)
```

---

## Data Integrity Rules

| Rule | Enforcement |
|---|---|
| Username uniqueness | DB unique constraint + 409 response in service |
| Foreign key integrity | SQLAlchemy + SQLite FK enforcement (PRAGMA foreign_keys = ON) |
| UUID generation | Server-side via `uuid.uuid4()` — never client-supplied |
| Timestamp UTC | All timestamps use `datetime.utcnow()` or SQLAlchemy `func.now()` with UTC |
| Enum values | Validated at Pydantic schema layer before reaching DB |
