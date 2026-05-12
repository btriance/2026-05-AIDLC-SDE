# Security Test Instructions — Support Ticket API

## Context

Security requirements are sourced exclusively from SD Elements project 452 (Support Ticket API). This document covers security verification steps aligned to the implemented SD Elements countermeasures.

---

## 1. Dependency Vulnerability Scan

Verifies: T186 (Update third-party libraries, priority 10)

```bash
# Install pip-audit
pip install pip-audit

# Scan installed packages for known CVEs
pip-audit -r requirements.txt

# Expected: 0 known vulnerabilities
# If CVEs found: update affected packages in requirements.txt
```

```bash
# Alternative: safety
pip install safety
safety check -r requirements.txt
```

---

## 2. Authentication Security Tests

### 2a. Anti-Enumeration (T517, T8)
Verify that wrong-password and unknown-user return identical responses:
```bash
# Wrong password for known user
curl -s -X POST http://127.0.0.1:8000/auth/login \
  -d "username=employee_user&password=wrongpassword" | jq .

# Unknown user
curl -s -X POST http://127.0.0.1:8000/auth/login \
  -d "username=doesnotexist&password=wrongpassword" | jq .

# Both must return: {"detail":"Incorrect username or password"}
```

### 2b. JWT Validation (T1919)
```bash
# Tampered token must return 401
curl -s http://127.0.0.1:8000/auth/me \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.tampered.signature" | jq .
# Expected: {"detail":"Could not validate credentials"}

# Expired token must return 401 with "expired" detail
# (Set JWT_EXPIRE_MINUTES=0 in .env, generate token, restore setting)
```

### 2c. Password Strength Enforcement (T5)
```bash
# Short password rejected
curl -s -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"short","role":"employee"}' | jq .
# Expected: 422

# Password equals username rejected
curl -s -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"testuser","role":"employee"}' | jq .
# Expected: 422
```

---

## 3. Authorization Security Tests

### 3a. Object-Level Authorization / Ticket Isolation (T378, T50)
```bash
# Login as employee A, create ticket, note ticket_id
# Login as employee B
# Employee B attempts to GET employee A's ticket
curl -s http://127.0.0.1:8000/tickets/$TICKET_ID \
  -H "Authorization: Bearer $EMPLOYEE_B_TOKEN" | jq .
# Expected: {"detail":"Ticket not found"} (404, not 403)
```

### 3b. Comment Visibility Enforcement (T2598)
```bash
# Agent adds internal comment
curl -s -X POST http://127.0.0.1:8000/tickets/$TICKET_ID/comments \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"body":"Internal only","is_internal":true}' | jq .

# Employee lists comments — must NOT include is_internal=true
curl -s http://127.0.0.1:8000/tickets/$TICKET_ID/comments \
  -H "Authorization: Bearer $EMPLOYEE_TOKEN" | jq '.[] | select(.is_internal==true)'
# Expected: empty output (no internal comments for employee)
```

### 3c. RBAC Enforcement (T338)
```bash
# Employee cannot update ticket status
curl -s -X PATCH http://127.0.0.1:8000/tickets/$TICKET_ID/status \
  -H "Authorization: Bearer $EMPLOYEE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"status":"resolved"}' | jq .
# Expected: {"detail":"Insufficient permissions"} (403)

# Agent cannot create tickets
curl -s -X POST http://127.0.0.1:8000/tickets/ \
  -H "Authorization: Bearer $AGENT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"T","description":"D","severity":"low"}' | jq .
# Expected: 403
```

---

## 4. Input Validation Tests

### 4a. SQL Injection (T38)
```bash
# Attempt SQL injection in ticket title
curl -s -X POST http://127.0.0.1:8000/tickets/ \
  -H "Authorization: Bearer $EMPLOYEE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"T\"; DROP TABLE tickets; --","description":"D","severity":"low"}' | jq .
# Expected: 201 (ORM treats as literal string, no SQL executed)
# Verify: tickets table still exists and record was created normally
```

### 4b. Oversized Request Body (T536)
```bash
# Generate 2MB payload
python -c "print('x' * 2_000_000)" > /tmp/bigbody.txt
curl -s -X POST http://127.0.0.1:8000/tickets/ \
  -H "Authorization: Bearer $EMPLOYEE_TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary @/tmp/bigbody.txt | jq .
# Expected: {"detail":"Request body too large"} (413)
```

### 4c. Whitespace-Only Fields (T34)
```bash
curl -s -X POST http://127.0.0.1:8000/tickets/ \
  -H "Authorization: Bearer $EMPLOYEE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"   ","description":"D","severity":"low"}' | jq .
# Expected: 422
```

---

## 5. Rate Limiting Tests (T1362)

```bash
# Auth login — 10/min limit
for i in $(seq 1 12); do
  STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
    -X POST http://127.0.0.1:8000/auth/login \
    -d "username=x&password=y")
  echo "Request $i: $STATUS"
done
# Expected: first 10 return 401, requests 11+ return 429
```

---

## 6. Information Exposure Tests (T2139, T1873)

```bash
# Verify hashed_password never in response
curl -s http://127.0.0.1:8000/auth/me \
  -H "Authorization: Bearer $EMPLOYEE_TOKEN" | jq 'has("hashed_password")'
# Expected: false

# Verify Server header absent
curl -s -I http://127.0.0.1:8000/health | grep -i "^server:"
# Expected: no output (server header suppressed by --no-server-header)

# Verify 500 errors don't leak stack traces
curl -s http://127.0.0.1:8000/nonexistent-endpoint | jq .
# Expected: {"detail":"Not Found"} (FastAPI default 404, no traceback)
```

---

## 7. Container Security Verification (T1174, T1191)

```bash
# Verify non-root user in container
docker compose exec api id
# Expected: uid=1000(appuser) gid=1000(appgroup)

# Verify no new privileges flag
docker inspect aws-aidlc-sde-api-1 | jq '.[0].HostConfig.SecurityOpt'
# Expected: ["no-new-privileges:true"]

# Verify capabilities dropped
docker inspect aws-aidlc-sde-api-1 | jq '.[0].HostConfig.CapDrop'
# Expected: ["ALL"]
```

---

## 8. Secrets Management Verification (T76, T1186)

```bash
# Verify JWT_SECRET_KEY has no default — app must fail without it
unset JWT_SECRET_KEY
python -c "from app.core.config import get_settings; get_settings()"
# Expected: pydantic_settings.main.ValidationError: jwt_secret_key field required

# Verify .env is gitignored
grep "^\.env$" .gitignore
# Expected: .env

# Verify no secrets in Dockerfile
grep -i "secret\|password\|key" Dockerfile
# Expected: no matches
```

---

## SD Elements CM Verification Summary

| CM | Test Section | Pass Criteria |
|---|---|---|
| T186 (p10) | Section 1 | `pip-audit` reports 0 CVEs |
| T517 + T8 (p6/5) | Section 2a | Identical 401 detail for wrong-pw and unknown-user |
| T1919 (p9) | Section 2b | Tampered/expired tokens → 401 |
| T5 (p5) | Section 2c | Short and username-matching passwords → 422 |
| T378 (p8) | Section 3a | Cross-employee ticket access → 404 |
| T2598 (p8) | Section 3b | Employee sees zero internal comments |
| T338 (p7) | Section 3c | RBAC violations → 403 |
| T38 (p10) | Section 4a | SQL injection treated as literal string |
| T536 (p8) | Section 4b | 2MB body → 413 |
| T34 (p5) | Section 4c | Whitespace-only fields → 422 |
| T1362 (p8) | Section 5 | 11th request → 429 |
| T2139 (p7) | Section 6 | No `hashed_password` in response |
| T1873 (p5) | Section 6 | No `Server:` header |
| T1174 (p9) | Section 7 | uid=1000 in container |
| T1191 (p8) | Section 7 | `cap_drop: ALL` confirmed |
| T76 (p10) | Section 8 | App fails without JWT_SECRET_KEY |
| T1186 (p10) | Section 8 | No secrets in Dockerfile |
