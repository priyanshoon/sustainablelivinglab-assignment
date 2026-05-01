from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Batch, BatchTrainer, Session as BatchSession, User, UserRole
from src.schemas import SessionCreateRequest, SessionResponse
from src.security import get_current_user

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SessionResponse:
    if current_user.role != UserRole.trainer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    if payload.end_time <= payload.start_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_time must be greater than start_time",
        )

    batch = db.scalar(select(Batch).where(Batch.id == payload.batch_id))
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

    trainer_assigned = db.scalar(
        select(BatchTrainer).where(
            BatchTrainer.batch_id == payload.batch_id,
            BatchTrainer.trainer_id == current_user.id,
        )
    )
    if not trainer_assigned:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Trainer not assigned to batch")

    session = BatchSession(
        batch_id=payload.batch_id,
        trainer_id=current_user.id,
        title=payload.title,
        date=payload.date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        created_at=datetime.now(timezone.utc),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return SessionResponse.model_validate(session)
