import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.comment import Comment


class CommentRepository:
    def create(
        self,
        db: Session,
        ticket_id: uuid.UUID,
        author_id: uuid.UUID,
        body: str,
        is_internal: bool,
    ) -> Comment:
        comment = Comment(
            id=uuid.uuid4(),
            ticket_id=ticket_id,
            author_id=author_id,
            body=body,
            is_internal=is_internal,
            created_at=datetime.utcnow(),
        )
        db.add(comment)
        db.commit()
        db.refresh(comment)
        return comment

    def find_by_ticket(
        self, db: Session, ticket_id: uuid.UUID, include_internal: bool
    ) -> List[Comment]:
        query = db.query(Comment).filter(Comment.ticket_id == ticket_id)
        if not include_internal:
            query = query.filter(Comment.is_internal == False)  # noqa: E712
        return query.order_by(Comment.created_at).all()

    def find_by_id(self, db: Session, comment_id: uuid.UUID) -> Optional[Comment]:
        return db.query(Comment).filter(Comment.id == comment_id).first()


comment_repository = CommentRepository()
