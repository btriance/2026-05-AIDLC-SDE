# UNIT-2 Code Generation Plan — Ticket & Comment API

## Unit Context

**Unit**: UNIT-2: Ticket & Comment API  
**Depends on**: UNIT-1 (all ORM models, auth service, dependencies, schemas already exist)  
**Workspace Root**: `/home/btriance/claude-test/aws-aidlc-sde`  
**Project Type**: Greenfield monolith (shared directory with UNIT-1)  
**PBT Extension**: Fully enforced — PBT-U2-01 through PBT-U2-11

## Schemas Already Defined in UNIT-1 (No Re-generation Needed)
- `app/schemas/ticket.py` — TicketCreate, TicketResponse, TicketStatusUpdate, TicketAssignUpdate ✅
- `app/schemas/comment.py` — CommentCreate, CommentResponse ✅

## Files to CREATE (New)
1. `app/repositories/ticket_repository.py`
2. `app/repositories/comment_repository.py`
3. `app/services/ticket_service.py`
4. `app/services/comment_service.py`
5. `app/routers/tickets.py`
6. `app/routers/comments.py`
7. `tests/unit/test_ticket_service.py` (PBT-U2-01 through PBT-U2-10)
8. `tests/unit/test_comment_service.py` (PBT-U2-04, PBT-U2-05, PBT-U2-08)
9. `tests/unit/test_visibility_invariants.py` (PBT-U2-11 — RuleBasedStateMachine)
10. `tests/integration/test_ticket_routes.py`
11. `tests/integration/test_comment_routes.py`

## Files to MODIFY (Existing)
12. `app/main.py` — add two `include_router()` calls for tickets and comments
13. `tests/conftest.py` — add ticket/comment fixtures for UNIT-2 tests

## Documentation
14. `aidlc-docs/construction/unit-2-ticket-comment-api/code/code-summary.md`

---

## Detailed Steps

### Step 1: Create `app/repositories/ticket_repository.py`
- [x] Implement `TicketRepository` class (singleton instance at module bottom)
- [ ] `create(db, title, description, severity, creator_id) → Ticket`
  - uuid4 PK, status=TicketStatus.open, assignee_id=None
  - db.add → db.commit → db.refresh → return
- [ ] `find_by_id(db, ticket_id) → Optional[Ticket]`
  - `db.query(Ticket).filter(Ticket.id == ticket_id).first()`
- [ ] `find_by_creator(db, creator_id, skip, limit) → List[Ticket]`
  - filter + offset(skip).limit(limit).all()
- [ ] `find_all(db, skip, limit) → List[Ticket]`
  - offset(skip).limit(limit).all()
- [ ] `update_status(db, ticket, status) → Ticket`
  - ticket.status = status; ticket.updated_at = datetime.utcnow(); commit; refresh
- [ ] `update_assignee(db, ticket, assignee_id) → Ticket`
  - ticket.assignee_id = assignee_id; ticket.updated_at = datetime.utcnow(); commit; refresh

**SD Elements**: T38 (ORM parameterized queries), T50 (UUID primary keys)

---

### Step 2: Create `app/repositories/comment_repository.py`
- [x] Implement `CommentRepository` class (singleton instance at module bottom)
- [ ] `create(db, ticket_id, author_id, body, is_internal) → Comment`
  - uuid4 PK; db.add → commit → refresh
- [ ] `find_by_ticket(db, ticket_id, include_internal) → List[Comment]`
  - Start: `db.query(Comment).filter(Comment.ticket_id == ticket_id)`
  - If `not include_internal`: `.filter(Comment.is_internal == False)` ← SQL WHERE (T2598)
  - `.order_by(Comment.created_at).all()`
- [ ] `find_by_id(db, comment_id) → Optional[Comment]`
  - `db.query(Comment).filter(Comment.id == comment_id).first()`

**SD Elements**: T2598 (SQL-level comment visibility), T38 (ORM), T50 (UUID PKs)

---

### Step 3: Create `app/services/ticket_service.py`
- [x] Implement `TicketService` class with private `_get_authorized_ticket()` kernel
- [ ] `_get_authorized_ticket(db, ticket_id, current_user) → Ticket` (Pattern 12)
  - find_by_id; if None → HTTP 404 "Ticket not found"
  - if employee and creator_id != current_user.id → HTTP 404 "Ticket not found"
  - return ticket
  - Log WARNING `{"event": "ticket_access_denied", ...}` on ownership failure
- [ ] `create_ticket(db, data, current_user) → Ticket`
  - if current_user.role == support_agent: raise HTTP 403 "Only employees can create tickets"
  - delegate to ticket_repository.create()
  - Log INFO `{"event": "ticket_created", "user_id": ..., "ticket_id": ...}`
- [ ] `list_tickets(db, current_user, skip, limit) → List[Ticket]`
  - employee → find_by_creator(current_user.id, skip, limit)
  - agent → find_all(skip, limit)
- [ ] `get_ticket(db, ticket_id, current_user) → Ticket`
  - delegate to _get_authorized_ticket()
- [ ] `update_status(db, ticket_id, status, current_user) → Ticket`
  - _get_authorized_ticket() → ticket_repository.update_status()
  - Log INFO `{"event": "ticket_status_updated", ...}`
- [ ] `assign_ticket(db, ticket_id, current_user) → Ticket`
  - _get_authorized_ticket() → ticket_repository.update_assignee(current_user.id)
  - Log INFO `{"event": "ticket_assigned", ...}`
- [ ] Singleton `ticket_service = TicketService()` at module bottom

**SD Elements**: T378 (object-level auth), T50 (404 not 403 for ownership), T45 (logging)

---

### Step 4: Create `app/services/comment_service.py`
- [x] Implement `CommentService` class
- [ ] `add_comment(db, ticket_id, data, current_user) → Comment`
  - Delegate ownership check to `ticket_service._get_authorized_ticket()`
  - is_internal = data.is_internal if agent else False ← silent override (BR-COMMENT-03)
  - comment_repository.create(db, ticket_id, current_user.id, data.body, is_internal)
  - Log INFO `{"event": "comment_added", "user_id": ..., "ticket_id": ..., "is_internal": ...}`
- [ ] `list_comments(db, ticket_id, current_user) → List[Comment]`
  - Delegate ownership check to `ticket_service._get_authorized_ticket()`
  - include_internal = (current_user.role == UserRole.support_agent)
  - comment_repository.find_by_ticket(db, ticket_id, include_internal)
- [ ] Singleton `comment_service = CommentService()` at module bottom

**SD Elements**: T2598 (visibility via include_internal), T378 (ownership delegation)

---

### Step 5: Create `app/routers/tickets.py`
- [x] `router = APIRouter(prefix="/tickets", tags=["tickets"])`
- [ ] `POST /` — `create_ticket`
  - `@limiter.limit("30/minute")`, `request: Request`
  - `Depends(get_current_user)`, body: `TicketCreate`, `response_model=TicketResponse`, `status_code=201`
  - Calls `ticket_service.create_ticket(db, data, current_user)`
- [ ] `GET /` — `list_tickets`
  - `@limiter.limit("60/minute")`, `request: Request`
  - `Depends(get_current_user)`, `skip: int = Query(0, ge=0)`, `limit: int = Query(100, ge=1, le=100)`
  - `response_model=List[TicketResponse]`
  - Calls `ticket_service.list_tickets(db, current_user, skip, limit)`
- [ ] `GET /{ticket_id}` — `get_ticket`
  - `@limiter.limit("60/minute")`, `request: Request`
  - `Depends(get_current_user)`, `ticket_id: uuid.UUID`, `response_model=TicketResponse`
  - Calls `ticket_service.get_ticket(db, ticket_id, current_user)`
- [ ] `PATCH /{ticket_id}/status` — `update_ticket_status`
  - `@limiter.limit("30/minute")`, `request: Request`
  - `Depends(require_agent)`, body: `TicketStatusUpdate`, `response_model=TicketResponse`
  - Calls `ticket_service.update_status(db, ticket_id, data.status, current_user)`
- [ ] `PATCH /{ticket_id}/assign` — `assign_ticket`
  - `@limiter.limit("30/minute")`, `request: Request`
  - `Depends(require_agent)`, `response_model=TicketResponse`
  - Calls `ticket_service.assign_ticket(db, ticket_id, current_user)`
  - No request body — assignee is always current_user

**SD Elements**: T1362 (rate limiting), T184 (auth on all routes), T338 (RBAC via require_agent), T403 (HTTP status codes)

---

### Step 6: Create `app/routers/comments.py`
- [x] `router = APIRouter(tags=["comments"])`  (no prefix — mounted under /tickets in main.py)
- [ ] `POST /{ticket_id}/comments` — `add_comment`
  - `@limiter.limit("30/minute")`, `request: Request`
  - `Depends(get_current_user)`, `ticket_id: uuid.UUID`, body: `CommentCreate`
  - `response_model=CommentResponse`, `status_code=201`
  - Calls `comment_service.add_comment(db, ticket_id, data, current_user)`
- [ ] `GET /{ticket_id}/comments` — `list_comments`
  - `@limiter.limit("60/minute")`, `request: Request`
  - `Depends(get_current_user)`, `ticket_id: uuid.UUID`
  - `response_model=List[CommentResponse]`
  - Calls `comment_service.list_comments(db, ticket_id, current_user)`

**SD Elements**: T1362 (rate limiting), T184 (auth on all routes), T2139 (explicit response_model)

---

### Step 7: Modify `app/main.py` — Mount New Routers
- [x] Add imports: `from app.routers import tickets as tickets_router, comments as comments_router`
- [ ] Add after existing `include_router(auth_router.router)`:
  - `app.include_router(tickets_router.router)`
  - `app.include_router(comments_router.router, prefix="/tickets")`

---

### Step 8: Modify `tests/conftest.py` — Add UNIT-2 Fixtures
- [x] Add `another_employee_credentials` fixture
- [ ] Add `another_registered_employee` fixture (uses `another_employee_credentials`)
- [ ] Add `another_employee_token` fixture
- [ ] Add `ticket_by_employee` fixture — creates a ticket via `POST /tickets` using `employee_token`
  - Returns the created ticket JSON dict
- [ ] Add `ticket_by_employee_id` fixture — returns UUID from `ticket_by_employee`

---

### Step 9: Create `tests/unit/test_ticket_service.py`
Hypothesis PBT tests for TicketService. All tests use in-memory DB via `db_session` fixture.

- [x] PBT-U2-01: `test_created_ticket_in_employee_list`
  - `@given(st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu','Ll','Nd'))))`
  - Create employee, create ticket, list tickets → ticket.id in list
- [ ] PBT-U2-02: `test_ticket_not_in_other_employee_list`
  - Two distinct employees, e1 creates ticket, list as e2 → ticket not in e2 list
- [ ] PBT-U2-03: `test_agent_sees_all_tickets`
  - `@given(st.integers(min_value=1, max_value=4))`
  - N employees each create 1 ticket, agent lists all → count == N
- [ ] PBT-U2-06: `test_status_update_refreshes_timestamp`
  - `@given(st.sampled_from(list(TicketStatus)))`
  - Record updated_at before, update status, assert new updated_at >= old, status matches
- [ ] PBT-U2-07: `test_assignment_sets_assignee_id`
  - `@settings(max_examples=20)`
  - Agent assigns ticket, verify ticket.assignee_id == agent.id
- [ ] PBT-U2-09: `test_employee_other_ticket_raises_404`
  - e1 creates ticket, e2 attempts get_ticket → HTTPException 404
- [ ] PBT-U2-10: `test_pagination_returns_correct_window`
  - `@given(st.integers(0,5), st.integers(1,3))`
  - Create 5 tickets, page through with skip/limit → no duplicates, union == all

**SD Elements**: T378 (ownership), T50 (enumeration protection)

---

### Step 10: Create `tests/unit/test_comment_service.py`
Hypothesis PBT tests for CommentService visibility rules.

- [x] PBT-U2-04: `test_internal_comment_invisible_to_employee`
  - `@given(st.text(min_size=1, max_size=100, alphabet=...) )`
  - Agent adds is_internal=True comment, employee lists → no comment with is_internal=True
- [ ] PBT-U2-05: `test_user_visible_comment_visible_to_both`
  - Employee adds comment (always is_internal=False), both employee and agent list → comment in both
- [ ] PBT-U2-08: `test_employee_is_internal_override`
  - `@given(st.booleans())`
  - Employee submits comment with is_internal=submitted_value, verify stored is_internal==False

**SD Elements**: T2598 (SQL visibility), BR-COMMENT-03 (override)

---

### Step 11: Create `tests/unit/test_visibility_invariants.py`
PBT-U2-11: Hypothesis `RuleBasedStateMachine` for combined visibility invariants.

- [x] Define `VisibilityMachine(RuleBasedStateMachine)`
  - State: in-memory DB, list of created ticket IDs, list of (comment_id, is_internal) tuples
  - Initialize: create one employee + one agent user
  - Rule `create_ticket`: employee creates ticket; add to state
  - Rule `add_public_comment`: agent or employee adds is_internal=False comment to random ticket
  - Rule `add_internal_comment`: agent adds is_internal=True comment to random ticket
  - Invariant `employee_never_sees_internal`: list comments as employee → count with is_internal=True == 0
  - Invariant `agent_sees_all`: agent comment count >= employee comment count for same ticket
- [ ] `TestVisibilityMachine = VisibilityMachine.TestCase`

**SD Elements**: T2598 (stateful verification)

---

### Step 12: Create `tests/integration/test_ticket_routes.py`
HTTP-level integration tests using TestClient.

- [x] `TestCreateTicket`:
  - `test_employee_can_create_ticket` → 201, all fields present
  - `test_agent_cannot_create_ticket` → 403
  - `test_create_ticket_missing_field` → 422
  - `test_create_ticket_invalid_severity` → 422
  - `test_create_ticket_no_auth` → 401
  - `test_create_ticket_whitespace_title_rejected` → 422
- [ ] `TestListTickets`:
  - `test_employee_only_sees_own_tickets` — two employees, each creates ticket, verify isolation
  - `test_agent_sees_all_tickets` — two employees create tickets, agent lists all
  - `test_pagination_skip_limit` — create 3, skip=1&limit=1 → 1 result
  - `test_list_no_auth` → 401
- [ ] `TestGetTicket`:
  - `test_employee_gets_own_ticket` → 200
  - `test_employee_cannot_get_others_ticket` → 404
  - `test_agent_gets_any_ticket` → 200
  - `test_ticket_not_found` → 404
  - `test_malformed_uuid` → 422
- [ ] `TestUpdateStatus`:
  - `test_agent_can_update_status` → 200, status changes
  - `test_employee_cannot_update_status` → 403
  - `test_invalid_status_value` → 422
  - `test_update_status_no_auth` → 401
- [ ] `TestAssignTicket`:
  - `test_agent_can_assign_ticket` → 200, assignee_id == agent.id
  - `test_assign_idempotent` → second assign returns 200, assignee_id unchanged
  - `test_employee_cannot_assign` → 403
  - `test_assign_no_auth` → 401

---

### Step 13: Create `tests/integration/test_comment_routes.py`
HTTP-level integration tests for comment endpoints.

- [x] `TestAddComment`:
  - `test_employee_can_add_comment_to_own_ticket` → 201, is_internal=False
  - `test_employee_cannot_add_comment_to_others_ticket` → 404
  - `test_agent_can_add_public_comment` → 201, is_internal=False
  - `test_agent_can_add_internal_comment` → 201, is_internal=True
  - `test_employee_is_internal_forced_false` — submit is_internal=True as employee → is_internal=False in response
  - `test_add_comment_to_nonexistent_ticket` → 404
  - `test_add_comment_no_auth` → 401
  - `test_empty_body_rejected` → 422
- [ ] `TestListComments`:
  - `test_employee_sees_public_not_internal` — agent adds internal, employee lists → only public
  - `test_agent_sees_all_comments` — agent adds internal + public, agent lists → both
  - `test_employee_cannot_list_others_ticket_comments` → 404
  - `test_list_comments_no_auth` → 401
  - `test_list_comments_nonexistent_ticket` → 404

---

### Step 14: Create `aidlc-docs/construction/unit-2-ticket-comment-api/code/code-summary.md`
- [x] Document all created/modified files with purpose and SD Elements refs
- [ ] List all PBT properties (PBT-U2-01 through PBT-U2-11) and their test locations
- [ ] SD Elements CM coverage table for UNIT-2

---

## SD Elements CM Coverage (UNIT-2 Code)

| CM | Priority | Implemented In |
|---|---|---|
| T378 | p8 | `ticket_service.py` (ownership), `comment_service.py` |
| T2598 | p8 | `comment_repository.py` (SQL WHERE) |
| T50 | p8 | `ticket_service.py` (404 for ownership violations) |
| T31 | p5 | schemas already done (UNIT-1) |
| T34 | p5 | schemas already done (UNIT-1) |
| T2600 | p7 | `ticket_repository.py`, `comment_repository.py` (pagination) |
| T2609 | p7 | `routers/tickets.py` (Query le=100) |
| T1362 | p8 | `routers/tickets.py`, `routers/comments.py` (rate limits) |
| T2139 | p7 | `routers/tickets.py`, `routers/comments.py` (response_model) |
| T403 | p8 | All routers (correct status codes) |
| T45 | p5 | `ticket_service.py`, `comment_service.py` (logging) |
| T184 | p9 | All routes (Depends(get_current_user)) |
| T338 | p7 | `routers/tickets.py` (require_agent on PATCH routes) |

## PBT Properties Summary

| ID | Test File | Description |
|---|---|---|
| PBT-U2-01 | `test_ticket_service.py` | Created ticket in employee list |
| PBT-U2-02 | `test_ticket_service.py` | Ticket not in other employee list |
| PBT-U2-03 | `test_ticket_service.py` | Agent sees all tickets |
| PBT-U2-04 | `test_comment_service.py` | Internal comment invisible to employee |
| PBT-U2-05 | `test_comment_service.py` | Public comment visible to both |
| PBT-U2-06 | `test_ticket_service.py` | Status update refreshes updated_at |
| PBT-U2-07 | `test_ticket_service.py` | Assignment sets assignee_id |
| PBT-U2-08 | `test_comment_service.py` | Employee is_internal forced False |
| PBT-U2-09 | `test_ticket_service.py` | Employee cross-ticket access → 404 |
| PBT-U2-10 | `test_ticket_service.py` | Pagination correctness |
| PBT-U2-11 | `test_visibility_invariants.py` | Stateful visibility machine |
