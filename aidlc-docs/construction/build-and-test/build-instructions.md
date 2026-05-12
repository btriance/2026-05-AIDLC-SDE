# Build Instructions — Support Ticket API

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.11+ | `python --version` to verify |
| pip | latest | `pip install --upgrade pip` |
| Docker | 24+ | For containerized build |
| Docker Compose | 2.x | `docker compose version` |

## Environment Variables (Required)

| Variable | Required | Description |
|---|---|---|
| `JWT_SECRET_KEY` | **Yes** | Minimum 32 random bytes, base64-encoded. App fails to start if absent. |
| `DATABASE_URL` | No | Defaults to `sqlite:///./data/support_tickets.db` |
| `JWT_EXPIRE_MINUTES` | No | Defaults to `60` |
| `SEED_EMPLOYEE_PASSWORD` | For seed only | Password for seeded employee user |
| `SEED_AGENT_PASSWORD` | For seed only | Password for seeded agent user |

---

## Option A: Local Development Build

### 1. Clone / Enter Project Root
```bash
cd /home/btriance/claude-test/aws-aidlc-sde
```

### 2. Create Virtual Environment
```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### 3. Install Runtime Dependencies
```bash
pip install -r requirements.txt
```

### 4. Install Development Dependencies
```bash
pip install -r requirements-dev.txt
```

### 5. Configure Environment
```bash
cp .env.example .env
# Edit .env and set JWT_SECRET_KEY:
# JWT_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
```

### 6. Run Database Migrations
```bash
alembic upgrade head
```

### 7. (Optional) Seed Database
```bash
SEED_EMPLOYEE_PASSWORD=EmployeePass99! \
SEED_AGENT_PASSWORD=AgentPass99! \
python scripts/seed.py
```

### 8. Start the API
```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Expected output**:
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Application startup complete.
```

**Verify build**: `curl http://127.0.0.1:8000/health` → `{"status":"ok","db":"ok"}`

---

## Option B: Docker Compose Build (Production-like)

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env — set JWT_SECRET_KEY at minimum
```

### 2. Build and Start
```bash
docker compose up --build
```

The `migrate` service runs `alembic upgrade head` first; the `api` service starts after migration completes.

**Expected output**:
```
migrate_1  | INFO  [alembic.runtime.migration] Running upgrade  -> 001, initial schema
api_1      | INFO  Support Ticket API started
api_1      | INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 3. Verify
```bash
curl http://127.0.0.1:8000/health
```

### 4. Stop
```bash
docker compose down
```

---

## Build Artifacts

| Artifact | Location | Created By |
|---|---|---|
| Database file | `./data/support_tickets.db` | Alembic migration |
| Docker image | `aws-aidlc-sde-api` | `docker compose build` |
| Python bytecode | `.venv/` | `pip install` |

---

## Troubleshooting

### `ValidationError: jwt_secret_key field required`
**Cause**: `JWT_SECRET_KEY` missing from environment / `.env` file.  
**Fix**: `export JWT_SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")`

### `ModuleNotFoundError: No module named 'app'`
**Cause**: Running from wrong directory or venv not activated.  
**Fix**: `cd` to project root; `source .venv/bin/activate`.

### `alembic.util.exc.CommandError: Can't locate revision`
**Cause**: Database from a previous migration state.  
**Fix**: `rm -f data/support_tickets.db && alembic upgrade head`
