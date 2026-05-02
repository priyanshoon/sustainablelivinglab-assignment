from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Attendance, Batch, BatchTrainer, Session as BatchSession, User, UserRole
from src.schemas import SessionAttendanceItem, SessionAttendanceResponse, SessionCreateRequest, SessionResponse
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


@router.get("/{id}/attendance", response_model=SessionAttendanceResponse)
def get_session_attendance(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SessionAttendanceResponse:
    if current_user.role != UserRole.trainer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    session = db.scalar(select(BatchSession).where(BatchSession.id == id))
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    if session.trainer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    rows = db.execute(
        select(Attendance, User)
        .join(User, User.id == Attendance.student_id)
        .where(Attendance.session_id == id)
        .order_by(Attendance.marked_at.desc())
    ).all()

    return SessionAttendanceResponse(
        session_id=id,
        attendance=[
            SessionAttendanceItem(
                student_id=user.id,
                student_name=user.name,
                student_email=user.email,
                status=attendance.status,
                marked_at=attendance.marked_at,
            )
            for attendance, user in rows
        ],
    )
