import uuid
from typing import List

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.limiter import limiter
from app.models.user import User
from app.schemas.comment import CommentCreate, CommentResponse
from app.services.comment_service import comment_service

router = APIRouter(tags=["comments"])


@router.post("/{ticket_id}/comments", response_model=CommentResponse, status_code=201)
@limiter.limit("30/minute")
async def add_comment(
    request: Request,
    ticket_id: uuid.UUID,
    data: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return comment_service.add_comment(db, ticket_id, data, current_user)


@router.get("/{ticket_id}/comments", response_model=List[CommentResponse])
@limiter.limit("60/minute")
async def list_comments(
    request: Request,
    ticket_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return comment_service.list_comments(db, ticket_id, current_user)
