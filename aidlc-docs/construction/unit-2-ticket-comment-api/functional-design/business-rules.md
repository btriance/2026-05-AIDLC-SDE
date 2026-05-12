# Business Rules — UNIT-2: Ticket & Comment API

## Rule Identifier Format: BR-{DOMAIN}-{NUMBER}

---

## Ticket Access Rules

### BR-TICKET-01: Employee Ticket Isolation
- **Rule**: Employees may only access tickets they created
- **Applies to**: GET /tickets (list), GET /tickets/{id} (detail), PATCH /tickets/{id}/status, PATCH /tickets/{id}/assign, POST /tickets/{id}/comments, GET /tickets/{id}/comments
- **Violation response**: HTTP 404 (not 403 — prevents ticket ID enumeration per SD Elements T50)
- **Test tag**: PBT-U2-09

### BR-TICKET-02: Agent Full Visibility
- **Rule**: Support agents may access any ticket regardless of creator
- **Applies to**: All ticket endpoints
- **Enforcement**: Service layer checks `current_user.role == support_agent` and skips ownership filter

### BR-TICKET-03: Only Employees Create Tickets
- **Rule**: `POST /tickets` is restricted to users with role `employee`
- **Enforcement**: `require_employee` dependency at router level OR service-level role check
- **Note**: Spec defines ticket creation as an employee action. Agents respond to tickets, not create them.
- **Violation response**: HTTP 403

### BR-TICKET-04: Status Update Agent Only
- **Rule**: `PATCH /tickets/{id}/status` is restricted to `support_agent` role
- **Enforcement**: `require_agent` dependency at router level
- **Violation response**: HTTP 403

### BR-TICKET-05: Assignment Agent Only
- **Rule**: `PATCH /tickets/{id}/assign` is restricted to `support_agent` role
- **Enforcement**: `require_agent` dependency at router level
- **Agent assigns to self only**: `assignee_id` is always set to `current_user.id` — no request body needed
- **Idempotent**: Re-assigning to the same agent is allowed and returns the ticket unchanged (except `updated_at` is refreshed)
- **Violation response**: HTTP 403

### BR-TICKET-06: updated_at Refresh on Mutation
- **Rule**: Every successful status update or assignment MUST refresh `updated_at`
- **Applies to**: `PATCH /tickets/{id}/status`, `PATCH /tickets/{id}/assign`
- **Test tag**: PBT-U2-06

---

## Comment Visibility Rules

### BR-COMMENT-01: Employee Comment Scope
- **Rule**: Employees receive only comments where `is_internal = false`
- **Enforcement**: SQL WHERE clause in `CommentRepository.find_by_ticket(include_internal=False)`
- **Test tag**: PBT-U2-04

### BR-COMMENT-02: Agent Comment Scope
- **Rule**: Agents receive all comments (user-visible AND internal)
- **Enforcement**: `CommentRepository.find_by_ticket(include_internal=True)` — no filter applied

### BR-COMMENT-03: Employee Cannot Create Internal Notes
- **Rule**: When an employee submits `is_internal=true`, the service FORCES `is_internal=False`
- **Enforcement**: `CommentService.add_comment()` — override before repository call
- **No error returned**: Silent override, not a 422
- **Test tag**: PBT-U2-08

### BR-COMMENT-04: Comment Ticket Ownership
- **Rule**: Employees may only comment on tickets they created
- **Applies to**: `POST /tickets/{id}/comments`, `GET /tickets/{id}/comments`
- **Violation response**: HTTP 404 (prevents ticket ID enumeration)
- **Agent exception**: Agents may comment on any ticket

### BR-COMMENT-05: Visibility Enforced at SQL Layer
- **Rule**: Comment filtering MUST be done in the SQL WHERE clause, not in application code post-fetch
- **Rationale**: SD Elements T2598 — prevents any accidental leakage of internal notes via pagination edge cases or future refactoring
- **Implementation**: `CommentRepository.find_by_ticket()` uses `WHERE is_internal = false` when `include_internal=False`

---

## Validation Rules

### BR-VALID-01: Ticket Title
- Non-empty, stripped of leading/trailing whitespace, 1–200 characters
- Minimum 1 non-whitespace character after strip

### BR-VALID-02: Ticket Description
- Non-empty, stripped of leading/trailing whitespace, 1–2000 characters

### BR-VALID-03: Ticket Severity
- Must be one of: `low`, `medium`, `high`
- 422 on invalid value

### BR-VALID-04: Status Value
- Must be one of: `open`, `in_progress`, `resolved`, `closed`
- 422 on invalid value

### BR-VALID-05: Comment Body
- Non-empty, stripped of leading/trailing whitespace, 1–5000 characters

### BR-VALID-06: Pagination Parameters
- `skip`: integer ≥ 0 (default 0)
- `limit`: integer 1–100 (default 100)
- 422 on invalid values

---

## Error Response Rules

### BR-ERROR-01: Not Found vs. Unauthorized
- Employees accessing another user's ticket receive **404**, not 403
- This prevents enumeration of valid ticket IDs (T50)

### BR-ERROR-02: Structured JSON Errors
- All error responses MUST return structured JSON: `{"detail": "<message>"}`
- Never return raw tracebacks

### BR-ERROR-03: Ticket Not Found
- If `ticket_id` does not exist in the database: HTTP 404 "Ticket not found"
- If ticket exists but employee lacks access: HTTP 404 "Ticket not found" (same message — no information leakage)

---

## PBT Property Index

| Property ID | Description | Rule Source |
|---|---|---|
| PBT-U2-01 | Ticket created by employee always appears in that employee's list | BR-TICKET-01 |
| PBT-U2-02 | Ticket created by employee X never appears in employee Y's list | BR-TICKET-01 |
| PBT-U2-03 | Agent list contains all tickets regardless of creator | BR-TICKET-02 |
| PBT-U2-04 | Internal comment is never returned to an employee | BR-COMMENT-01 |
| PBT-U2-05 | User-visible comment is returned to both employees and agents | BR-COMMENT-01, BR-COMMENT-02 |
| PBT-U2-06 | Status update always refreshes updated_at; status reflects new value | BR-TICKET-06 |
| PBT-U2-07 | Assignment always sets assignee_id to the acting agent's id | BR-TICKET-05 |
| PBT-U2-08 | Employee-submitted is_internal=True is silently forced to False | BR-COMMENT-03 |
| PBT-U2-09 | Employee access to another employee's ticket returns 404 | BR-TICKET-01 |
| PBT-U2-10 | Pagination skip+limit returns correct window without duplicates | BR-VALID-06 |
| PBT-U2-11 | Stateful: mixed create/list/status sequences maintain visibility invariants | All visibility rules |
