import logging
import uuid
from typing import List

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.ticket import Ticket, TicketStatus
from app.models.user import User, UserRole
from app.repositories.ticket_repository import ticket_repository
from app.schemas.ticket import TicketCreate

logger = logging.getLogger(__name__)


class TicketService:
    def _get_authorized_ticket(
        self, db: Session, ticket_id: uuid.UUID, current_user: User
    ) -> Ticket:
        ticket = ticket_repository.find_by_id(db, ticket_id)
        if ticket is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found",
            )
        if (
            current_user.role == UserRole.employee
            and ticket.creator_id != current_user.id
        ):
            logger.warning(
                "ticket_access_denied user_id=%s ticket_id=%s",
                current_user.id,
                ticket_id,
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found",
            )
        return ticket

    def create_ticket(
        self, db: Session, data: TicketCreate, current_user: User
    ) -> Ticket:
        if current_user.role == UserRole.support_agent:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only employees can create tickets",
            )
        ticket = ticket_repository.create(
            db,
            title=data.title,
            description=data.description,
            severity=data.severity,
            creator_id=current_user.id,
        )
        logger.info("ticket_created user_id=%s ticket_id=%s", current_user.id, ticket.id)
        return ticket

    def list_tickets(
        self, db: Session, current_user: User, skip: int, limit: int
    ) -> List[Ticket]:
        if current_user.role == UserRole.employee:
            return ticket_repository.find_by_creator(
                db, current_user.id, skip, limit
            )
        return ticket_repository.find_all(db, skip, limit)

    def get_ticket(
        self, db: Session, ticket_id: uuid.UUID, current_user: User
    ) -> Ticket:
        return self._get_authorized_ticket(db, ticket_id, current_user)

    def update_status(
        self,
        db: Session,
        ticket_id: uuid.UUID,
        new_status: TicketStatus,
        current_user: User,
    ) -> Ticket:
        ticket = self._get_authorized_ticket(db, ticket_id, current_user)
        ticket = ticket_repository.update_status(db, ticket, new_status)
        logger.info(
            "ticket_status_updated user_id=%s ticket_id=%s new_status=%s",
            current_user.id,
            ticket_id,
            new_status,
        )
        return ticket

    def assign_ticket(
        self, db: Session, ticket_id: uuid.UUID, current_user: User
    ) -> Ticket:
        ticket = self._get_authorized_ticket(db, ticket_id, current_user)
        ticket = ticket_repository.update_assignee(db, ticket, current_user.id)
        logger.info(
            "ticket_assigned user_id=%s ticket_id=%s", current_user.id, ticket_id
        )
        return ticket


ticket_service = TicketService()
