from datetime import datetime, timedelta, timezone
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Integer, func, select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Attendance, AttendanceStatus, Batch, BatchInvite, BatchStudent, BatchTrainer, Institution, Session as BatchSession, User, UserRole
from src.schemas import (
    BatchSummaryResponse,
    BatchCreateRequest,
    BatchInviteResponse,
    BatchResponse,
    JoinBatchRequest,
    JoinBatchResponse,
)
from src.security import get_current_user

router = APIRouter(prefix="/batches", tags=["batches"])


@router.post("", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def create_batch(
    payload: BatchCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BatchResponse:
    if current_user.role not in {UserRole.trainer, UserRole.institution}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    institution = db.scalar(select(Institution).where(Institution.id == payload.institution_id))
    if not institution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found")

    if current_user.role == UserRole.institution and current_user.institution_id != payload.institution_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Institution mismatch")

    if current_user.role == UserRole.trainer and current_user.institution_id != payload.institution_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Institution mismatch")

    batch = Batch(name=payload.name, institution_id=payload.institution_id)
    db.add(batch)
    db.commit()
    db.refresh(batch)

    if current_user.role == UserRole.trainer:
        db.add(BatchTrainer(batch_id=batch.id, trainer_id=current_user.id))
        db.commit()

    return BatchResponse.model_validate(batch)


@router.post("/{id}/invite", response_model=BatchInviteResponse, status_code=status.HTTP_201_CREATED)
def create_batch_invite(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BatchInviteResponse:
    if current_user.role != UserRole.trainer:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    batch = db.scalar(select(Batch).where(Batch.id == id))
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

    trainer_assigned = db.scalar(
        select(BatchTrainer).where(
            BatchTrainer.batch_id == id,
            BatchTrainer.trainer_id == current_user.id,
        )
    )
    if not trainer_assigned:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Trainer not assigned to batch")

    invite = BatchInvite(
        batch_id=id,
        token=secrets.token_urlsafe(24),
        created_by=current_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        used=False,
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return BatchInviteResponse.model_validate(invite)


@router.post("/join", response_model=JoinBatchResponse, status_code=status.HTTP_201_CREATED)
def join_batch(
    payload: JoinBatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JoinBatchResponse:
    if current_user.role != UserRole.student:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    invite = db.scalar(select(BatchInvite).where(BatchInvite.token == payload.token))
    if not invite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invite not found")

    if invite.used:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invite already used")

    expires_at = invite.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invite expired")

    existing_membership = db.scalar(
        select(BatchStudent).where(
            BatchStudent.batch_id == invite.batch_id,
            BatchStudent.student_id == current_user.id,
        )
    )
    if existing_membership:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Student already in batch")

    db.add(BatchStudent(batch_id=invite.batch_id, student_id=current_user.id))
    invite.used = True
    db.commit()

    return JoinBatchResponse(
        batch_id=invite.batch_id,
        student_id=current_user.id,
        message="Joined batch successfully",
    )


@router.get("/{id}/summary", response_model=BatchSummaryResponse)
def get_batch_summary(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> BatchSummaryResponse:
    if current_user.role != UserRole.institution:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    batch = db.scalar(select(Batch).where(Batch.id == id))
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

    if current_user.institution_id != batch.institution_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    total_sessions = db.scalar(select(func.count(BatchSession.id)).where(BatchSession.batch_id == id)) or 0
    total_students = db.scalar(select(func.count(BatchStudent.student_id)).where(BatchStudent.batch_id == id)) or 0

    attendance_counts = db.execute(
        select(
            func.count(Attendance.id),
            func.sum(func.cast(Attendance.status == AttendanceStatus.present, Integer)),
            func.sum(func.cast(Attendance.status == AttendanceStatus.absent, Integer)),
            func.sum(func.cast(Attendance.status == AttendanceStatus.late, Integer)),
        )
        .join(BatchSession, BatchSession.id == Attendance.session_id)
        .where(BatchSession.batch_id == id)
    ).one()

    return BatchSummaryResponse(
        batch_id=id,
        total_sessions=total_sessions,
        total_students=total_students,
        total_records=attendance_counts[0] or 0,
        present_count=attendance_counts[1] or 0,
        absent_count=attendance_counts[2] or 0,
        late_count=attendance_counts[3] or 0,
    )
