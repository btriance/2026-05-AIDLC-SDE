# Component Methods — Support Ticket API

**Note**: This document defines method signatures and high-level purposes. Detailed business logic, validation rules, and PBT property identification are defined in Functional Design (Construction Phase).

---

## UserRepository (`app/repositories/user_repository.py`)

```python
class UserRepository:
    def find_by_username(self, db: Session, username: str) -> Optional[User]
    # Returns User matching username, or None if not found.

    def find_by_id(self, db: Session, user_id: UUID) -> Optional[User]
    # Returns User matching id, or None if not found.

    def create(self, db: Session, username: str, hashed_password: str, role: UserRole) -> User
    # Persists a new User record and returns it.
```

---

## TicketRepository (`app/repositories/ticket_repository.py`)

```python
class TicketRepository:
    def create(self, db: Session, title: str, description: str,
               severity: Severity, creator_id: UUID) -> Ticket
    # Persists new Ticket with status=open, assignee=None.

    def find_by_id(self, db: Session, ticket_id: UUID) -> Optional[Ticket]
    # Returns Ticket by primary key, or None.

    def find_by_creator(self, db: Session, creator_id: UUID,
                        skip: int, limit: int) -> List[Ticket]
    # Returns tickets owned by the given creator, paginated.

    def find_all(self, db: Session, skip: int, limit: int) -> List[Ticket]
    # Returns all tickets regardless of creator, paginated.

    def update_status(self, db: Session, ticket: Ticket, status: TicketStatus) -> Ticket
    # Updates status field and refreshes updated_at; returns updated Ticket.

    def update_assignee(self, db: Session, ticket: Ticket, assignee_id: UUID) -> Ticket
    # Sets assignee_id and refreshes updated_at; returns updated Ticket.
```

---

## CommentRepository (`app/repositories/comment_repository.py`)

```python
class CommentRepository:
    def create(self, db: Session, ticket_id: UUID, author_id: UUID,
               body: str, is_internal: bool) -> Comment
    # Persists a new Comment record and returns it.

    def find_by_ticket(self, db: Session, ticket_id: UUID,
                       include_internal: bool) -> List[Comment]
    # Returns comments for a ticket. When include_internal=False,
    # filters out is_internal=True rows.

    def find_by_id(self, db: Session, comment_id: UUID) -> Optional[Comment]
    # Returns Comment by primary key, or None.
```

---

## AuthService (`app/services/auth_service.py`)

```python
class AuthService:
    def authenticate_user(self, db: Session, username: str, password: str) -> Optional[User]
    # Looks up user by username, verifies password hash.
    # Returns User on success, None on failure.

    def create_access_token(self, user: User) -> str
    # Creates signed JWT containing user_id and role.
    # Expiry set from settings.JWT_EXPIRE_MINUTES.

    def verify_token(self, token: str) -> TokenData
    # Decodes and validates JWT signature and expiry.
    # Returns TokenData(user_id, role). Raises 401 on failure.

    def hash_password(self, plain_password: str) -> str
    # Returns bcrypt hash of the plain text password.

    def verify_password(self, plain_password: str, hashed_password: str) -> bool
    # Compares plain password against stored bcrypt hash.
```

---

## TicketService (`app/services/ticket_service.py`)

```python
class TicketService:
    def create_ticket(self, db: Session, data: TicketCreate,
                      current_user: User) -> Ticket
    # Validates current_user.role == employee.
    # Creates ticket via TicketRepository. Returns Ticket.

    def list_tickets(self, db: Session, current_user: User,
                     skip: int, limit: int) -> List[Ticket]
    # Employees: delegates to find_by_creator(current_user.id).
    # Agents: delegates to find_all().

    def get_ticket(self, db: Session, ticket_id: UUID,
                   current_user: User) -> Ticket
    # Fetches ticket by id. Raises 404 if not found.
    # Employees: raises 404 if ticket.creator_id != current_user.id.
    # Agents: no additional restriction.

    def update_status(self, db: Session, ticket_id: UUID,
                      status: TicketStatus, current_user: User) -> Ticket
    # Validates current_user.role == support_agent (enforced at router level).
    # Fetches ticket, updates status via TicketRepository.

    def assign_ticket(self, db: Session, ticket_id: UUID,
                      current_user: User) -> Ticket
    # Validates current_user.role == support_agent (enforced at router level).
    # Assigns ticket.assignee_id = current_user.id via TicketRepository.
```

---

## CommentService (`app/services/comment_service.py`)

```python
class CommentService:
    def add_comment(self, db: Session, ticket_id: UUID, data: CommentCreate,
                    current_user: User) -> Comment
    # Fetches ticket; raises 404 if not found.
    # Employees: raises 404 if ticket.creator_id != current_user.id.
    # Employees: forces is_internal=False regardless of request body.
    # Agents: accepts any is_internal value.
    # Creates comment via CommentRepository.

    def list_comments(self, db: Session, ticket_id: UUID,
                      current_user: User) -> List[Comment]
    # Fetches ticket (with ownership check for employees).
    # Employees: include_internal=False.
    # Agents: include_internal=True.
    # Delegates to CommentRepository.find_by_ticket().
```

---

## Auth Dependencies (`app/dependencies/auth.py`)

```python
async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User
# Decodes Bearer JWT via AuthService.verify_token().
# Loads User from UserRepository.find_by_id().
# Raises HTTP 401 if token invalid, expired, or user not found.

async def require_agent(
    current_user: User = Depends(get_current_user)
) -> User
# Raises HTTP 403 if current_user.role != support_agent.
# Returns current_user unchanged if authorized.
```

---

## Database (`app/database.py`)

```python
def get_db() -> Generator[Session, None, None]
# FastAPI dependency. Yields a SQLAlchemy Session per request.
# Ensures session is closed after request completes.
```

---

## Config (`app/config.py`)

```python
class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./support_tickets.db"
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60
    RATE_LIMIT_DEFAULT: str = "60/minute"

settings = Settings()
```
