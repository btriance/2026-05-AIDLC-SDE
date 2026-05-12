"""PBT-U2-11: Stateful RuleBasedStateMachine for comment visibility invariants."""
import uuid

from hypothesis import settings
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, rule
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.ticket import Severity
from app.models.user import UserRole
from app.repositories.user_repository import user_repository
from app.schemas.comment import CommentCreate
from app.schemas.ticket import TicketCreate
from app.services.auth_service import auth_service
from app.services.comment_service import comment_service
from app.services.ticket_service import ticket_service

TEST_DB_URL = "sqlite:///:memory:"


class VisibilityMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.engine = create_engine(
            TEST_DB_URL, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(bind=self.engine)
        Session = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = Session()
        self.employee = None
        self.agent = None
        self.ticket_ids: list = []

    @initialize()
    def setup_users(self):
        emp_hash = auth_service.hash_password("Emppass99!")
        agt_hash = auth_service.hash_password("Agtpass99!")
        self.employee = user_repository.create(
            self.db, f"emp{uuid.uuid4().hex[:6]}", emp_hash, UserRole.employee
        )
        self.agent = user_repository.create(
            self.db, f"agt{uuid.uuid4().hex[:6]}", agt_hash, UserRole.support_agent
        )

    @rule()
    def create_ticket(self):
        data = TicketCreate(
            title="Ticket", description="Description", severity=Severity.medium
        )
        t = ticket_service.create_ticket(self.db, data, self.employee)
        self.ticket_ids.append(t.id)

    @rule()
    def add_public_comment(self):
        if not self.ticket_ids:
            return
        tid = self.ticket_ids[0]
        data = CommentCreate(body="Public comment", is_internal=False)
        comment_service.add_comment(self.db, tid, data, self.employee)

    @rule()
    def add_internal_comment(self):
        if not self.ticket_ids:
            return
        tid = self.ticket_ids[0]
        data = CommentCreate(body="Internal note", is_internal=True)
        comment_service.add_comment(self.db, tid, data, self.agent)

    @invariant()
    def employee_never_sees_internal_comments(self):
        for tid in self.ticket_ids:
            emp_comments = comment_service.list_comments(self.db, tid, self.employee)
            assert all(
                not c.is_internal for c in emp_comments
            ), f"Employee received internal comment for ticket {tid}"

    @invariant()
    def agent_sees_at_least_as_many_comments_as_employee(self):
        for tid in self.ticket_ids:
            emp_count = len(
                comment_service.list_comments(self.db, tid, self.employee)
            )
            agt_count = len(
                comment_service.list_comments(self.db, tid, self.agent)
            )
            assert agt_count >= emp_count, (
                f"Agent sees {agt_count} comments but employee sees {emp_count} "
                f"for ticket {tid}"
            )

    def teardown(self):
        self.db.close()
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()


TestVisibilityMachine = VisibilityMachine.TestCase
TestVisibilityMachine.settings = settings(max_examples=30, stateful_step_count=10)
