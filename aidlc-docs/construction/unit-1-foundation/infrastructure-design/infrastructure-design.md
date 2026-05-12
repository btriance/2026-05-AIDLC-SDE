# Infrastructure Design — UNIT-1: Foundation

## Deployment Target

**Environment**: On-premises single host  
**Orchestration**: Docker Compose v2  
**Deployment model**: Single container, single host  
**HTTPS**: Terminated by operator-managed reverse proxy (nginx, Caddy, or Traefik) in front of the service; the application itself runs HTTP on port 8000 internally

---

## Compute

### Application Container

| Property | Value |
|---|---|
| Base image | `python:3.11-slim` |
| Exposed port | `8000` (uvicorn) |
| ASGI server | `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1` |
| Restart policy | `restart: on-failure` (Docker Compose), max 5 attempts |
| User | Non-root (`appuser`, uid 1000) — SD Elements T1174 (Create non-root users for containers) |
| Read-only root FS | No — application writes Alembic migration artifacts and SQLite WAL files; `/app/data` volume is the writable path |
| Capabilities | Drop all (`cap_drop: [ALL]`) — SD Elements T1191 (Restrict Linux Kernel Capabilities) |

### Resource Constraints (Docker Compose)

For an internal tool, hard limits are set as a safety net against runaway processes, not for performance tuning:

```yaml
deploy:
  resources:
    limits:
      cpus: "1.0"
      memory: 512M
    reservations:
      cpus: "0.25"
      memory: 128M
```

---

## Storage

### SQLite Database

| Property | Value |
|---|---|
| Engine | SQLite 3.x (bundled with Python 3.11) |
| File location (container) | `/app/data/support_tickets.db` |
| Persistence | Named Docker volume: `support_tickets_data` mounted to `/app/data` |
| WAL mode | Enabled (`PRAGMA journal_mode=WAL`) — improves concurrent read performance |
| FK enforcement | `PRAGMA foreign_keys=ON` on every connection (event listener) |
| Backup | Operator responsibility; volume can be copied with `docker cp` or mounted backup script |

### Volume Configuration

```yaml
volumes:
  support_tickets_data:
    driver: local
```

The volume survives container replacement, image upgrades, and `docker compose down`. Data is destroyed only with `docker compose down -v` (explicit volume deletion).

---

## Networking

### Docker Compose Network

```yaml
networks:
  app_network:
    driver: bridge
```

The application container is on `app_network`. No inter-container communication needed for Unit 1 (single service + embedded SQLite). The reverse proxy joins this network to reach port 8000 without exposing the port to the host directly.

### Port Mapping

```yaml
ports:
  - "127.0.0.1:8000:8000"   # Bind to loopback only — reverse proxy handles external access
```

Binding to `127.0.0.1` rather than `0.0.0.0` prevents direct external access; all traffic must pass through the reverse proxy (HTTPS, access control headers).

**SD Elements ref**: T1196 (Open only needed ports on containers, priority 8)

---

## Environment Configuration

### Environment Variables

All configuration injected via environment variables at runtime. Never baked into the Docker image.

| Variable | Required | Description |
|---|---|---|
| `JWT_SECRET_KEY` | **Yes** | HMAC-SHA256 signing secret. Generate with `openssl rand -base64 32`. No default — container refuses to start if absent. |
| `JWT_EXPIRE_MINUTES` | No | Token lifetime in minutes. Default: `60`. |
| `DATABASE_URL` | No | SQLAlchemy URL. Default: `sqlite:////app/data/support_tickets.db`. |
| `LOG_LEVEL` | No | Python logging level. Default: `INFO`. |

### Development: `.env` File

A `.env` file is used for local development only. It is **never committed to version control** (enforced via `.gitignore`).

```
# .env.example — committed to repo as a template (no real secrets)
JWT_SECRET_KEY=CHANGEME_generate_with_openssl_rand_base64_32
JWT_EXPIRE_MINUTES=60
```

### Production: Environment Variables

On the on-premises host, variables are set in the shell environment or injected via a secrets manager. The Docker Compose `env_file:` directive is acceptable for on-premises use if the `.env` file has restricted permissions (`chmod 600`).

**SD Elements refs**: T76 (No hardcoded secrets, p10), T1186 (No secrets in Dockerfiles, p10)

---

## Migration Execution

### Strategy

Alembic migrations run as a **separate one-shot container** or as an entrypoint step before the application starts. The recommended approach for Docker Compose:

```yaml
# docker-compose.yml
services:
  migrate:
    image: support-ticket-api:latest
    command: alembic upgrade head
    environment:
      DATABASE_URL: sqlite:////app/data/support_tickets.db
      JWT_SECRET_KEY: ${JWT_SECRET_KEY}
    volumes:
      - support_tickets_data:/app/data
    depends_on: []

  api:
    image: support-ticket-api:latest
    depends_on:
      migrate:
        condition: service_completed_successfully
    ...
```

The `api` service only starts after `migrate` exits with code 0. This guarantees schema is current before requests are served.

### Seed Data

Seed script (`scripts/seed.py`) run once after initial migration:

```bash
docker compose run --rm api python scripts/seed.py
```

Seed passwords provided via environment variables:
```
SEED_EMPLOYEE_PASSWORD=<password>
SEED_AGENT_PASSWORD=<password>
```

The seed script is idempotent — checks for existing usernames before inserting.

---

## Logging

### Log Destination

Application logs written to **stdout/stderr**. Docker captures these via its default JSON log driver. Operators can route to files, syslog, or log aggregators via Docker's `--log-driver` option without modifying the application.

### Log Configuration

```python
# app/main.py startup
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
```

Access logs: uvicorn `--access-log` enabled (default). Each request logged with method, path, status, and duration.

**SD Elements refs**: T45 (Log security events, p5), T1152 (Configure container logging level, p3), T1153 (Verify logging level, p3)

---

## Health Check

A `/health` endpoint is exposed for Docker health check and reverse proxy liveness probing:

```yaml
# docker-compose.yml
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
  interval: 30s
  timeout: 5s
  retries: 3
  start_period: 10s
```

The endpoint returns HTTP 200 `{"status": "ok"}` when the application is running and the database is reachable.

---

## Dockerfile

```dockerfile
FROM python:3.11-slim

# Create non-root user (SD Elements T1174)
RUN groupadd -r appgroup && useradd -r -g appgroup -u 1000 appuser

WORKDIR /app

# Install dependencies as root, then drop privileges
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Create data directory with correct ownership
RUN mkdir -p /app/data && chown appuser:appgroup /app/data

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
```

**SD Elements refs**: T1174 (Non-root container user, p9), T1186 (No secrets in Dockerfile, p10), T4751 (Reduce container attack surface, p10)

No `ENV` directives for secrets. No credentials in any layer. `--no-server-header` suppresses server identification (SEC-API-04, T1873).

---

## Docker Compose (Complete)

See `deployment-architecture.md` for the full `docker-compose.yml` content.

---

## Security Hardening Summary

| Control | Implementation | SD Elements Ref |
|---|---|---|
| Non-root container user | `appuser` (uid 1000) | T1174 (p9) |
| Drop all capabilities | `cap_drop: [ALL]` | T1191 (p8) |
| Loopback port binding | `127.0.0.1:8000:8000` | T1196 (p8) |
| No secrets in Dockerfile | Env vars only | T1186 (p10) |
| No secrets in image layers | No `ENV` for credentials | T1186 (p10) |
| Restart policy | `on-failure` max 5 | T1207 (p8) |
| Structured logging | stdout, LOG_LEVEL configurable | T1152 (p3), T45 (p5) |
| No server header | `--no-server-header` uvicorn flag | T1873 (p5) |
| Volume isolation | Named volume for data only | T1233 (p6) |
