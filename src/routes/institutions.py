from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Integer, func, select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Attendance, AttendanceStatus, Batch, BatchStudent, Institution, Session as BatchSession, User, UserRole
from src.schemas import (
    InstitutionCreateRequest,
    InstitutionResponse,
    InstitutionSummaryResponse,
    ProgrammeSummaryResponse,
)
from src.security import get_current_user

router = APIRouter(prefix="/institutions", tags=["institutions"])


@router.post("", response_model=InstitutionResponse, status_code=status.HTTP_201_CREATED)
def create_institution(
    payload: InstitutionCreateRequest,
    db: Session = Depends(get_db),
) -> InstitutionResponse:
    existing = db.scalar(select(Institution).where(Institution.name == payload.name))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Institution already exists")

    institution = Institution(name=payload.name)
    db.add(institution)
    db.commit()
    db.refresh(institution)
    return InstitutionResponse.model_validate(institution)


@router.get("/{id}/summary", response_model=InstitutionSummaryResponse)
def get_institution_summary(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InstitutionSummaryResponse:
    if current_user.role != UserRole.programme_manager:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    institution = db.scalar(select(Institution).where(Institution.id == id))
    if not institution:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found")

    total_batches = db.scalar(select(func.count(Batch.id)).where(Batch.institution_id == id)) or 0
    total_sessions = db.scalar(
        select(func.count(BatchSession.id)).join(Batch, Batch.id == BatchSession.batch_id).where(Batch.institution_id == id)
    ) or 0
    total_students = db.scalar(
        select(func.count(func.distinct(BatchStudent.student_id)))
        .join(Batch, Batch.id == BatchStudent.batch_id)
        .where(Batch.institution_id == id)
    ) or 0

    attendance_counts = db.execute(
        select(
            func.count(Attendance.id),
            func.sum(func.cast(Attendance.status == AttendanceStatus.present, Integer)),
            func.sum(func.cast(Attendance.status == AttendanceStatus.absent, Integer)),
            func.sum(func.cast(Attendance.status == AttendanceStatus.late, Integer)),
        )
        .join(BatchSession, BatchSession.id == Attendance.session_id)
        .join(Batch, Batch.id == BatchSession.batch_id)
        .where(Batch.institution_id == id)
    ).one()

    return InstitutionSummaryResponse(
        institution_id=id,
        total_batches=total_batches,
        total_sessions=total_sessions,
        total_students=total_students,
        total_records=attendance_counts[0] or 0,
        present_count=attendance_counts[1] or 0,
        absent_count=attendance_counts[2] or 0,
        late_count=attendance_counts[3] or 0,
    )


programme_router = APIRouter(prefix="/programme", tags=["programme"])


@programme_router.get("/summary", response_model=ProgrammeSummaryResponse)
def get_programme_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProgrammeSummaryResponse:
    if current_user.role != UserRole.programme_manager:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    total_institutions = db.scalar(select(func.count(Institution.id))) or 0
    total_batches = db.scalar(select(func.count(Batch.id))) or 0
    total_sessions = db.scalar(select(func.count(BatchSession.id))) or 0
    total_students = db.scalar(select(func.count(User.id)).where(User.role == UserRole.student)) or 0

    attendance_counts = db.execute(
        select(
            func.count(Attendance.id),
            func.sum(func.cast(Attendance.status == AttendanceStatus.present, Integer)),
            func.sum(func.cast(Attendance.status == AttendanceStatus.absent, Integer)),
            func.sum(func.cast(Attendance.status == AttendanceStatus.late, Integer)),
        )
    ).one()

    return ProgrammeSummaryResponse(
        total_institutions=total_institutions,
        total_batches=total_batches,
        total_sessions=total_sessions,
        total_students=total_students,
        total_records=attendance_counts[0] or 0,
        present_count=attendance_counts[1] or 0,
        absent_count=attendance_counts[2] or 0,
        late_count=attendance_counts[3] or 0,
    )
