# Unit Test Execution — Support Ticket API

## Prerequisites

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
```

No running server or database needed — all unit tests use in-memory SQLite.

---

## Run All Unit Tests

```bash
pytest tests/unit/ -v
```

### Run with Coverage
```bash
pytest tests/unit/ -v --cov=app --cov-report=term-missing
```

### Run a Specific File
```bash
pytest tests/unit/test_auth_service.py -v
pytest tests/unit/test_ticket_service.py -v
pytest tests/unit/test_comment_service.py -v
pytest tests/unit/test_visibility_invariants.py -v
```

---

## Test Files and Properties

### UNIT-1 Tests

**`tests/unit/test_auth_service.py`** — PBT-U1-01 through PBT-U1-08
| Property | Description |
|---|---|
| PBT-U1-01 | Hash round-trip: `verify(plain, hash(plain))` always True |
| PBT-U1-02 | Hash never equals plaintext |
| PBT-U1-03 | Wrong password always fails verification |
| PBT-U1-04 | Two hashes of same password differ (salt uniqueness) |
| PBT-U1-05 | user_id survives JWT round-trip |
| PBT-U1-06 | Role survives JWT round-trip |
| PBT-U1-07 | Expired token raises 401 with "expired" in detail |
| PBT-U1-08 | Tampered token raises 401 |

**`tests/unit/test_user_repository.py`** — PBT-U1-09 through PBT-U1-11
| Property | Description |
|---|---|
| PBT-U1-09 | Write/read round-trip preserves all fields |
| PBT-U1-10 | Duplicate username raises IntegrityError |
| PBT-U1-11 | RuleBasedStateMachine: registration sequences maintain uniqueness |

### UNIT-2 Tests

**`tests/unit/test_ticket_service.py`** — PBT-U2-01 through PBT-U2-10 (7 properties)
| Property | Description |
|---|---|
| PBT-U2-01 | Ticket created by employee always in their list |
| PBT-U2-02 | Ticket not in other employee's list |
| PBT-U2-03 | Agent sees all tickets regardless of creator |
| PBT-U2-06 | Status update refreshes `updated_at` and sets correct status |
| PBT-U2-07 | Assignment sets `assignee_id` to acting agent's id |
| PBT-U2-09 | Employee access to another's ticket raises HTTP 404 |
| PBT-U2-10 | Pagination `skip`/`limit` returns correct window without duplicates |

**`tests/unit/test_comment_service.py`** — PBT-U2-04, 05, 08
| Property | Description |
|---|---|
| PBT-U2-04 | Internal comment never returned to employee |
| PBT-U2-05 | User-visible comment returned to both employee and agent |
| PBT-U2-08 | Employee `is_internal=True` submission always stored as `False` |

**`tests/unit/test_visibility_invariants.py`** — PBT-U2-11
| Property | Description |
|---|---|
| PBT-U2-11 | Stateful RuleBasedStateMachine: employee never sees internal; agent comment count ≥ employee count |

---

## Expected Results

```
tests/unit/test_auth_service.py::test_hash_roundtrip PASSED
tests/unit/test_auth_service.py::test_hash_not_plaintext PASSED
... (8 auth service tests)
tests/unit/test_user_repository.py::test_create_read_roundtrip PASSED
... (3 user repository tests)
tests/unit/test_ticket_service.py::test_created_ticket_in_employee_list PASSED
... (7 ticket service tests)
tests/unit/test_comment_service.py::test_internal_comment_invisible_to_employee PASSED
... (3 comment service tests)
tests/unit/test_visibility_invariants.py::TestVisibilityMachine::... PASSED

========================= 22+ passed in X.Xs =========================
```

---

## Hypothesis Settings

Hypothesis database is stored in `.hypothesis/` — commit this directory to reproduce failures.

To run with more examples (slower but more thorough):
```bash
pytest tests/unit/ -v --hypothesis-seed=0
```

To run with the database (replays previously found failures first):
```bash
pytest tests/unit/ -v  # default behavior
```

### Controlling Hypothesis Verbosity
```bash
# Show each generated example:
pytest tests/unit/ -v -p no:hypothesis  # disable shrinking for debugging
```

---

## Interpreting Failures

**`Falsifying example found`**: Hypothesis found a counterexample to a property. The output shows the minimal input that triggers the failure. Fix the implementation, then run again.

**`health check failed`**: Hypothesis strategy produces too many invalid inputs. Check `assume()` or `filter()` conditions — they may be too restrictive.

**`IntegrityError` in tests**: Likely a DB state leak between tests. Each PBT test creates its own in-memory DB and drops it in `finally` — verify the teardown is executing.
