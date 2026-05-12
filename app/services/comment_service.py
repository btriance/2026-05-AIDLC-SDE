import logging
import uuid
from typing import List

from sqlalchemy.orm import Session

from app.models.comment import Comment
from app.models.user import User, UserRole
from app.repositories.comment_repository import comment_repository
from app.schemas.comment import CommentCreate
from app.services.ticket_service import ticket_service

logger = logging.getLogger(__name__)


class CommentService:
    def add_comment(
        self,
        db: Session,
        ticket_id: uuid.UUID,
        data: CommentCreate,
        current_user: User,
    ) -> Comment:
        ticket_service._get_authorized_ticket(db, ticket_id, current_user)
        is_internal = (
            data.is_internal if current_user.role == UserRole.support_agent else False
        )
        comment = comment_repository.create(
            db,
            ticket_id=ticket_id,
            author_id=current_user.id,
            body=data.body,
            is_internal=is_internal,
        )
        logger.info(
            "comment_added user_id=%s ticket_id=%s is_internal=%s",
            current_user.id,
            ticket_id,
            is_internal,
        )
        return comment

    def list_comments(
        self, db: Session, ticket_id: uuid.UUID, current_user: User
    ) -> List[Comment]:
        ticket_service._get_authorized_ticket(db, ticket_id, current_user)
        include_internal = current_user.role == UserRole.support_agent
        return comment_repository.find_by_ticket(db, ticket_id, include_internal)


comment_service = CommentService()
