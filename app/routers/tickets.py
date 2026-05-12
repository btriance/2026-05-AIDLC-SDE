import uuid
from typing import List

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user, require_agent
from app.limiter import limiter
from app.models.user import User
from app.schemas.ticket import TicketCreate, TicketResponse, TicketStatusUpdate
from app.services.ticket_service import ticket_service

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("/", response_model=TicketResponse, status_code=201)
@limiter.limit("30/minute")
async def create_ticket(
    request: Request,
    data: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ticket_service.create_ticket(db, data, current_user)


@router.get("/", response_model=List[TicketResponse])
@limiter.limit("60/minute")
async def list_tickets(
    request: Request,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ticket_service.list_tickets(db, current_user, skip, limit)


@router.get("/{ticket_id}", response_model=TicketResponse)
@limiter.limit("60/minute")
async def get_ticket(
    request: Request,
    ticket_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ticket_service.get_ticket(db, ticket_id, current_user)


@router.patch("/{ticket_id}/status", response_model=TicketResponse)
@limiter.limit("30/minute")
async def update_ticket_status(
    request: Request,
    ticket_id: uuid.UUID,
    data: TicketStatusUpdate,
    current_user: User = Depends(require_agent),
    db: Session = Depends(get_db),
):
    return ticket_service.update_status(db, ticket_id, data.status, current_user)


@router.patch("/{ticket_id}/assign", response_model=TicketResponse)
@limiter.limit("30/minute")
async def assign_ticket(
    request: Request,
    ticket_id: uuid.UUID,
    current_user: User = Depends(require_agent),
    db: Session = Depends(get_db),
):
    return ticket_service.assign_ticket(db, ticket_id, current_user)
