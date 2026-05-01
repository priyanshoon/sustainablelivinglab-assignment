from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Attendance, BatchStudent, Session as BatchSession, User, UserRole
from src.schemas import AttendanceMarkRequest, AttendanceResponse
from src.security import get_current_user

router = APIRouter(prefix="/attendance", tags=["attendance"])


@router.post("/mark", response_model=AttendanceResponse, status_code=status.HTTP_201_CREATED)
def mark_attendance(
    payload: AttendanceMarkRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttendanceResponse:
    if current_user.role != UserRole.student:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    session = db.scalar(select(BatchSession).where(BatchSession.id == payload.session_id))
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    enrolled = db.scalar(
        select(BatchStudent).where(
            BatchStudent.batch_id == session.batch_id,
            BatchStudent.student_id == current_user.id,
        )
    )
    if not enrolled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student is not enrolled in this session batch",
        )

    now = datetime.now(timezone.utc)
    session_start = datetime.combine(session.date, session.start_time, tzinfo=timezone.utc)
    session_end = datetime.combine(session.date, session.end_time, tzinfo=timezone.utc)
    if not (session_start <= now <= session_end):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Attendance can only be marked during an active session",
        )

    existing = db.scalar(
        select(Attendance).where(
            Attendance.session_id == payload.session_id,
            Attendance.student_id == current_user.id,
        )
    )
    if existing:
        existing.status = payload.status
        existing.marked_at = now
        db.commit()
        db.refresh(existing)
        return AttendanceResponse.model_validate(existing)

    attendance = Attendance(
        session_id=payload.session_id,
        student_id=current_user.id,
        status=payload.status,
        marked_at=now,
    )
    db.add(attendance)
    db.commit()
    db.refresh(attendance)
    return AttendanceResponse.model_validate(attendance)
