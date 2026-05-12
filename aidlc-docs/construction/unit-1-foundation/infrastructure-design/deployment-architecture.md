# Deployment Architecture — UNIT-1: Foundation

## Architecture Diagram

```
                        Internet / Corporate Network
                                    │
                          ┌─────────▼─────────┐
                          │   Reverse Proxy    │
                          │ (nginx / Caddy /   │
                          │  Traefik)          │
                          │  HTTPS :443        │
                          │  TLS termination   │
                          └─────────┬─────────┘
                                    │ HTTP (loopback)
                          ┌─────────▼─────────┐
                          │  Docker Host       │
                          │  (On-Premises)     │
                          │                   │
                          │  ┌─────────────┐  │
                          │  │  migrate    │  │
                          │  │  (one-shot) │  │
                          │  │  alembic    │  │
                          │  │  upgrade    │  │
                          │  └──────┬──────┘  │
                          │         │ exits 0  │
                          │  ┌──────▼──────┐  │
                          │  │    api      │  │
                          │  │  FastAPI    │  │
                          │  │  uvicorn    │  │
                          │  │  :8000      │  │
                          │  │  (appuser)  │  │
                          │  └──────┬──────┘  │
                          │         │          │
                          │  ┌──────▼──────┐  │
                          │  │   Volume    │  │
                          │  │  /app/data  │  │
                          │  │  *.db file  │  │
                          │  └─────────────┘  │
                          └───────────────────┘
```

---

## File Structure (Project Root)

```
/                               ← workspace root (git repo root)
├── app/                        ← application source (Unit 1 scope)
│   ├── main.py
│   ├── core/
│   │   └── config.py
│   ├── database.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── ticket.py
│   │   └── comment.py
│   ├── schemas/
│   │   ├── user.py
│   │   ├── ticket.py
│   │   ├── comment.py
│   │   └── token.py
│   ├── repositories/
│   │   └── user_repository.py  ← Unit 1 only
│   ├── services/
│   │   └── auth_service.py     ← Unit 1 only
│   ├── dependencies/
│   │   └── auth.py
│   └── routers/
│       └── auth.py             ← Unit 1 only
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 001_initial_schema.py
├── scripts/
│   └── seed.py
├── tests/
│   ├── unit/                   ← Unit 1 tests
│   │   ├── test_auth_service.py
│   │   └── test_user_repository.py
│   └── integration/
│       └── test_auth_routes.py
├── Dockerfile
├── docker-compose.yml
├── docker-compose.override.yml ← dev overrides (not committed with secrets)
├── .env.example                ← template (committed, no secrets)
├── .gitignore                  ← includes .env, *.db, data/
├── alembic.ini
├── requirements.txt
└── requirements-dev.txt
```

---

## docker-compose.yml

```yaml
version: "3.9"

services:
  migrate:
    image: support-ticket-api:latest
    build:
      context: .
      dockerfile: Dockerfile
    command: alembic upgrade head
    env_file:
      - .env
    volumes:
      - support_tickets_data:/app/data
    networks:
      - app_network

  api:
    image: support-ticket-api:latest
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:8000:8000"
    env_file:
      - .env
    volumes:
      - support_tickets_data:/app/data
    networks:
      - app_network
    restart: on-failure:5
    depends_on:
      migrate:
        condition: service_completed_successfully
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 15s
    deploy:
      resources:
        limits:
          cpus: "1.0"
          memory: 512M
        reservations:
          cpus: "0.25"
          memory: 128M
    cap_drop:
      - ALL
    read_only: false
    security_opt:
      - no-new-privileges:true

volumes:
  support_tickets_data:
    driver: local

networks:
  app_network:
    driver: bridge
```

---

## .env.example

```bash
# Copy to .env and fill in values. Never commit .env to version control.

# REQUIRED: Generate with: openssl rand -base64 32
JWT_SECRET_KEY=CHANGEME_generate_with_openssl_rand_base64_32

# Optional overrides
JWT_EXPIRE_MINUTES=60
LOG_LEVEL=INFO
# DATABASE_URL=sqlite:////app/data/support_tickets.db
```

---

## .gitignore (additions)

```
# Secrets and runtime data
.env
data/
*.db
*.db-shm
*.db-wal

# Python
__pycache__/
*.pyc
.pytest_cache/
.hypothesis/
```

---

## alembic.ini (key settings)

```ini
[alembic]
script_location = alembic
sqlalchemy.url = %(DATABASE_URL)s
```

`alembic/env.py` reads `DATABASE_URL` from the environment (via pydantic-settings `get_settings()`), so no database URL is hardcoded in `alembic.ini`.

---

## Operational Runbook

### Initial Deployment

```bash
# 1. Clone repo on the on-premises host
git clone <repo> support-ticket-api
cd support-ticket-api

# 2. Set environment variables
cp .env.example .env
# Edit .env: set JWT_SECRET_KEY=$(openssl rand -base64 32)

# 3. Build image
docker compose build

# 4. Run migrations
docker compose run --rm migrate

# 5. Seed initial users (first deploy only)
JWT_SECRET_KEY=$(grep JWT_SECRET_KEY .env | cut -d= -f2) \
SEED_EMPLOYEE_PASSWORD=<choose> \
SEED_AGENT_PASSWORD=<choose> \
docker compose run --rm api python scripts/seed.py

# 6. Start service
docker compose up -d api
```

### Upgrade Deployment

```bash
# 1. Pull/rebuild new image
git pull
docker compose build

# 2. Run migrations (safe to re-run; alembic skips already-applied)
docker compose run --rm migrate

# 3. Restart API container
docker compose up -d --force-recreate api
```

### Log Access

```bash
docker compose logs api           # tail logs
docker compose logs -f api        # follow
docker compose logs --since 1h api # last hour
```

### Database Backup

```bash
# Stop writes (optional for consistency; SQLite WAL handles concurrent reads)
docker compose stop api

# Copy database file
docker cp $(docker compose ps -q api):/app/data/support_tickets.db ./backup-$(date +%Y%m%d).db

# Resume
docker compose start api
```

---

## Infrastructure Component Summary

| Component | Technology | Scope |
|---|---|---|
| Runtime | Python 3.11-slim Docker image | Unit 1 + 2 |
| ASGI server | uvicorn (workers=1) | Unit 1 + 2 |
| Database | SQLite 3.x | Unit 1 + 2 |
| Persistence | Docker named volume | Unit 1 + 2 |
| Migrations | Alembic (one-shot service) | Unit 1 (schema), Unit 2 (data) |
| Orchestration | Docker Compose v2 | Unit 1 + 2 |
| TLS | Operator reverse proxy (not in scope) | External |
| Secrets | Environment variables / `.env` | Unit 1 + 2 |
| Logging | stdout → Docker log driver | Unit 1 + 2 |
