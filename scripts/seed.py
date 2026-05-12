"""Seed database with initial users, tickets, and comments. Idempotent."""
import os
import sys
import uuid
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.exc import IntegrityError

from app.database import Base, SessionLocal, engine
from app.models.comment import Comment
from app.models.ticket import Severity, Ticket, TicketStatus
from app.models.user import User, UserRole
from app.services.auth_service import auth_service


def get_required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        print(f"ERROR: {name} environment variable is required")
        sys.exit(1)
    return value


def seed():
    employee_password = get_required_env("SEED_EMPLOYEE_PASSWORD")
    agent_password = get_required_env("SEED_AGENT_PASSWORD")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # Seed users
        employee = db.query(User).filter(User.username == "employee_user").first()
        if employee is None:
            employee = User(
                username="employee_user",
                hashed_password=auth_service.hash_password(employee_password),
                role=UserRole.employee,
            )
            db.add(employee)
            db.commit()
            db.refresh(employee)
            print(f"Created employee_user (id={employee.id})")
        else:
            print("employee_user already exists — skipping")

        agent = db.query(User).filter(User.username == "agent_user").first()
        if agent is None:
            agent = User(
                username="agent_user",
                hashed_password=auth_service.hash_password(agent_password),
                role=UserRole.support_agent,
            )
            db.add(agent)
            db.commit()
            db.refresh(agent)
            print(f"Created agent_user (id={agent.id})")
        else:
            print("agent_user already exists — skipping")

        # Seed tickets (only if none exist)
        existing_tickets = db.query(Ticket).count()
        if existing_tickets == 0:
            tickets_data = [
                ("Login page broken", "Cannot log in — getting 500 error", Severity.high, TicketStatus.open),
                ("Export CSV slow", "CSV export takes more than 5 minutes for large datasets", Severity.medium, TicketStatus.in_progress),
                ("Update email address", "Need to change my work email in profile", Severity.low, TicketStatus.open),
            ]
            created_tickets = []
            for title, desc, severity, status in tickets_data:
                t = Ticket(
                    title=title,
                    description=desc,
                    severity=severity,
                    status=status,
                    creator_id=employee.id,
                    assignee_id=agent.id if status == TicketStatus.in_progress else None,
                )
                db.add(t)
                created_tickets.append(t)
            db.commit()
            for t in created_tickets:
                db.refresh(t)
            print(f"Created {len(created_tickets)} tickets")

            # Seed comments on the first ticket
            first_ticket = created_tickets[0]
            public_comment = Comment(
                ticket_id=first_ticket.id,
                author_id=agent.id,
                body="I'm looking into this now. Can you provide the exact error message?",
                is_internal=False,
            )
            internal_note = Comment(
                ticket_id=first_ticket.id,
                author_id=agent.id,
                body="Internal note: looks like a session timeout bug. Assigning to backend team.",
                is_internal=True,
            )
            db.add(public_comment)
            db.add(internal_note)
            db.commit()
            print("Created 2 comments on ticket 1 (1 public, 1 internal)")
        else:
            print(f"Tickets already exist ({existing_tickets}) — skipping ticket/comment seed")

    finally:
        db.close()

    print("Seed complete.")


if __name__ == "__main__":
    seed()
