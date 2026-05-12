# Business Logic Model — UNIT-1: Foundation

## 1. User Registration Flow

```
Input: RegisterRequest { username, password, role }

1. Validate input (Pydantic schema)
   - username: 1–50 chars, stripped
   - password: see BR-AUTH-05 (SD Elements guidance pending)
   - role: must be "employee" or "support_agent"

2. Check username uniqueness
   UserRepository.find_by_username(db, username)
   → If found: raise 409 Conflict { "detail": "Username already registered" }

3. Hash password
   AuthService.hash_password(password) → bcrypt hash string

4. Persist user
   UserRepository.create(db, username, hashed_password, role)

5. Issue token
   AuthService.create_access_token(user) → JWT string

6. Return TokenResponse { access_token, token_type: "bearer" }
```

---

## 2. User Login Flow

```
Input: LoginRequest { username, password }

1. Validate input (Pydantic schema)

2. Look up user
   UserRepository.find_by_username(db, username)
   → If not found: raise 401 Unauthorized { "detail": "Incorrect username or password" }
   (Note: same error message as wrong password — avoids username enumeration)

3. Verify password
   AuthService.verify_password(password, user.hashed_password)
   → If False: raise 401 Unauthorized { "detail": "Incorrect username or password" }

4. Issue token
   AuthService.create_access_token(user) → JWT string

5. Return TokenResponse { access_token, token_type: "bearer" }
```

---

## 3. JWT Token Structure

```json
Header: { "alg": "HS256", "typ": "JWT" }

Payload: {
  "sub": "<user_id as string>",
  "role": "<employee|support_agent>",
  "exp": <unix timestamp: now + JWT_EXPIRE_MINUTES * 60>
}

Signature: HMAC-SHA256(header.payload, JWT_SECRET_KEY)
```

**Key decisions**:
- `sub` (subject) carries the user ID (UUID as string)
- `role` is embedded in the token to avoid DB lookup on every authorization check
- Expiry controlled by `JWT_EXPIRE_MINUTES` env var (default: 60 minutes)
- Algorithm: HS256 (symmetric; adequate for single-service internal tool)

---

## 4. Token Validation Flow (get_current_user dependency)

```
Input: Bearer token from Authorization header

1. Extract token from "Authorization: Bearer <token>" header
   → If missing/malformed: raise 401 Unauthorized

2. Decode JWT
   python-jose: jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
   → If expired: raise 401 Unauthorized { "detail": "Token has expired" }
   → If invalid signature: raise 401 Unauthorized { "detail": "Could not validate credentials" }
   → If malformed: raise 401 Unauthorized

3. Extract claims
   token_data = TokenData(user_id=payload["sub"], role=payload["role"])
   → If claims missing: raise 401 Unauthorized

4. Load user from DB
   UserRepository.find_by_id(db, token_data.user_id)
   → If not found (deleted user): raise 401 Unauthorized

5. Return User object (injected into route handler via Depends)
```

---

## 5. Role Guard Flow (require_agent dependency)

```
Input: User object (from get_current_user)

1. Check role
   → If user.role != "support_agent": raise 403 Forbidden { "detail": "Support agent access required" }

2. Return User object unchanged
```

---

## 6. Password Hashing Model

**Algorithm**: bcrypt via `passlib[bcrypt]`

```
hash_password(plain: str) -> str:
    CryptContext(schemes=["bcrypt"]).hash(plain)
    → Returns bcrypt hash string (includes salt; non-deterministic)

verify_password(plain: str, hashed: str) -> bool:
    CryptContext(schemes=["bcrypt"]).verify(plain, hashed)
    → Returns True if plain matches hashed; False otherwise
```

**Properties**:
- Hashing is non-deterministic (different salt per call)
- Verification is deterministic given the same hash
- bcrypt cost factor: default (12 rounds) — suitable for internal tool
- Plaintext password is NEVER stored or logged

---

## 7. Database Session Lifecycle

```
get_db() FastAPI dependency:
  db = SessionLocal()
  try:
    yield db           ← route handler executes here
  finally:
    db.close()         ← always closed, even on exception
```

Each HTTP request receives a fresh, independent database session. Sessions are never shared across requests.

---

## 8. Configuration Loading

```
Settings (pydantic-settings BaseSettings):
  DATABASE_URL        : str  = "sqlite:///./support_tickets.db"
  JWT_SECRET_KEY      : str  (required — no default; must be set in env)
  JWT_ALGORITHM       : str  = "HS256"
  JWT_EXPIRE_MINUTES  : int  = 60
  RATE_LIMIT_DEFAULT  : str  = "60/minute"

settings = Settings()   ← singleton loaded at startup from .env / environment
```

`JWT_SECRET_KEY` has no default — startup fails loudly if not provided. This prevents accidental deployment with an empty or predictable secret.
