# Domain Entities — UNIT-2: Ticket & Comment API

## Overview

UNIT-2 operates entirely on domain entities defined in UNIT-1. No new ORM models are introduced. This document describes the business-level entity contract as consumed by UNIT-2 services.

---

## Ticket

**Source**: `app/models/ticket.py` (defined in UNIT-1)

| Field | Type | Business Meaning |
|---|---|---|
| `id` | UUID (PK) | Immutable unique identifier assigned at creation |
| `title` | str (1–200 chars) | Short description of the issue |
| `description` | str (1–2000 chars) | Full detail of the reported issue |
| `severity` | Severity enum | Impact level: `low` \| `medium` \| `high` |
| `status` | TicketStatus enum | Lifecycle state: `open` \| `in_progress` \| `resolved` \| `closed` |
| `creator_id` | UUID (FK → users) | User who created the ticket; immutable after creation |
| `assignee_id` | UUID (FK → users) \| None | Agent assigned to handle the ticket; null until assigned |
| `created_at` | datetime | Timestamp set once at creation |
| `updated_at` | datetime | Refreshed on every mutation (status change, assignment) |

**Invariants**:
- `creator_id` is always an employee's user ID
- `assignee_id` is always a support_agent's user ID (or null)
- `status` starts as `open`; never null
- `updated_at >= created_at`

---

## Comment

**Source**: `app/models/comment.py` (defined in UNIT-1)

| Field | Type | Business Meaning |
|---|---|---|
| `id` | UUID (PK) | Immutable unique identifier assigned at creation |
| `ticket_id` | UUID (FK → tickets) | Ticket this comment belongs to |
| `author_id` | UUID (FK → users) | User who wrote the comment |
| `body` | str (1–5000 chars) | Comment text |
| `is_internal` | bool | `true` = internal note (agents only); `false` = user-visible |
| `created_at` | datetime | Timestamp set at creation; immutable |

**Invariants**:
- `is_internal` set at creation; never mutated
- If author is an employee, `is_internal` is ALWAYS `false` (forced server-side)
- If author is an agent, `is_internal` reflects the submitted value

---

## Enumerations

### Severity
```
low | medium | high
```
Order significance: informational only; no priority logic is derived from severity in this system.

### TicketStatus
```
open → in_progress → resolved → closed
```
Transitions: any status → any status (no enforced state machine in UNIT-2; all four values are always valid targets for a PATCH update). Status transitions are unrestricted — an agent may set `closed → open` if needed.

---

## Entity Relationships

```
User (1) ─── creates ──── (N) Ticket
User (0..1) ─ assigned to ─ (N) Ticket
User (1) ─── authors ──── (N) Comment
Ticket (1) ── has ──────── (N) Comment
```

- A user may create many tickets
- A ticket has at most one assignee
- A ticket has zero or more comments
- A comment belongs to exactly one ticket and exactly one author

---

## Value Objects

### Pagination Parameters
- `skip: int` — number of records to skip (default 0, min 0)
- `limit: int` — maximum records to return (default 100, max 100)
- Applied consistently to: `GET /tickets`, `GET /tickets/{id}/comments`

### Visibility Context
A derived, stateless context passed by services to repositories:
- `include_internal: bool` — `True` for agents, `False` for employees
- Determines SQL WHERE clause applied by `CommentRepository.find_by_ticket()`
