# Performance Test Instructions — Support Ticket API

## Performance Requirements (from NFR Design)

| Endpoint Category | p99 Target | Notes |
|---|---|---|
| Auth (`/auth/login`, `/auth/register`) | < 500ms | bcrypt hashing adds ~100–200ms |
| Ticket reads (`GET /tickets`, `GET /tickets/{id}`) | < 100ms | Paginated, indexed queries |
| Ticket mutations (`POST`, `PATCH`) | < 150ms | Single INSERT or UPDATE |
| Comment reads | < 100ms | SQL-filtered query |
| Comment creates | < 150ms | Single INSERT |

**Concurrency target**: Acceptable for < 100 simultaneous internal users (single-host SQLite deployment).

---

## Setup

### 1. Start the API (Docker Compose)
```bash
cp .env.example .env
# Set JWT_SECRET_KEY
docker compose up --build -d
```

### 2. Seed Test Data
```bash
SEED_EMPLOYEE_PASSWORD=TestPass99! SEED_AGENT_PASSWORD=AgentPass99! \
docker compose exec api python scripts/seed.py
```

### 3. Install locust (load testing tool)
```bash
pip install locust
```

---

## Load Test with locust

### Create `locustfile.py` (temporary, not committed)
```python
from locust import HttpUser, task, between

EMPLOYEE_TOKEN = None  # Fill after login
AGENT_TOKEN = None

class EmployeeUser(HttpUser):
    wait_time = between(0.5, 2)

    def on_start(self):
        resp = self.client.post("/auth/login", data={
            "username": "employee_user", "password": "TestPass99!"
        })
        self.token = resp.json()["access_token"]

    @task(3)
    def list_tickets(self):
        self.client.get(
            "/tickets/",
            headers={"Authorization": f"Bearer {self.token}"}
        )

    @task(1)
    def create_ticket(self):
        self.client.post(
            "/tickets/",
            json={"title": "Load test ticket", "description": "desc", "severity": "low"},
            headers={"Authorization": f"Bearer {self.token}"}
        )
```

### Run Load Test
```bash
# 10 concurrent users, 2 users/second ramp-up, 60-second duration
locust -f locustfile.py --host=http://127.0.0.1:8000 \
  --users 10 --spawn-rate 2 --run-time 60s --headless \
  --html performance-report.html
```

---

## Rate Limit Verification

The following test verifies that rate limits trigger correctly:

```bash
# Auth login rate limit (10/min): send 11 rapid requests, expect 429 on 11th
for i in $(seq 1 11); do
  curl -s -o /dev/null -w "%{http_code}\n" \
    -X POST http://127.0.0.1:8000/auth/login \
    -d "username=nobody&password=wrong"
done
# Expected: 10x 401, 1x 429
```

---

## Acceptable Thresholds

| Metric | Acceptable | Concerning |
|---|---|---|
| p99 auth response time | < 500ms | > 1000ms |
| p99 ticket list response | < 200ms | > 500ms |
| Error rate under 10 users | < 1% | > 5% |
| Rate limit 429 responses | Expected when exceeded | Unexpected 429s = misconfigured limits |

---

## Notes

- SQLite serializes writes; under high concurrent write load, `OperationalError: database is locked` may appear. This is expected for SQLite and acceptable for the single-host internal tool deployment. Migration to PostgreSQL resolves this if scale increases.
- Performance tests are **not** part of CI/CD pipeline for this project (internal tool, known low volume).
- Run performance tests against Docker Compose (`--build`) to reflect production-like environment, not local `--reload` mode.
