import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.ticket import Severity, Ticket, TicketStatus


class TicketRepository:
    def create(
        self,
        db: Session,
        title: str,
        description: str,
        severity: Severity,
        creator_id: uuid.UUID,
    ) -> Ticket:
        ticket = Ticket(
            id=uuid.uuid4(),
            title=title,
            description=description,
            severity=severity,
            status=TicketStatus.open,
            creator_id=creator_id,
            assignee_id=None,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        return ticket

    def find_by_id(self, db: Session, ticket_id: uuid.UUID) -> Optional[Ticket]:
        return db.query(Ticket).filter(Ticket.id == ticket_id).first()

    def find_by_creator(
        self, db: Session, creator_id: uuid.UUID, skip: int, limit: int
    ) -> List[Ticket]:
        return (
            db.query(Ticket)
            .filter(Ticket.creator_id == creator_id)
            .offset(skip)
            .limit(limit)
            .all()
        )

    def find_all(self, db: Session, skip: int, limit: int) -> List[Ticket]:
        return db.query(Ticket).offset(skip).limit(limit).all()

    def update_status(
        self, db: Session, ticket: Ticket, status: TicketStatus
    ) -> Ticket:
        ticket.status = status
        ticket.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(ticket)
        return ticket

    def update_assignee(
        self, db: Session, ticket: Ticket, assignee_id: uuid.UUID
    ) -> Ticket:
        ticket.assignee_id = assignee_id
        ticket.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(ticket)
        return ticket


ticket_repository = TicketRepository()
