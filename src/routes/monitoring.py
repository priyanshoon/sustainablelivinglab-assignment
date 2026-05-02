from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Attendance, User
from src.schemas import MonitoringAttendanceItem, MonitoringAttendanceResponse
from src.security import require_monitoring_token

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/attendance", response_model=MonitoringAttendanceResponse)
def get_monitoring_attendance(
    db: Session = Depends(get_db),
    _token_payload: dict = Depends(require_monitoring_token),
) -> MonitoringAttendanceResponse:
    rows = db.execute(
        select(Attendance, User)
        .join(User, User.id == Attendance.student_id)
        .order_by(Attendance.marked_at.desc())
    ).all()

    return MonitoringAttendanceResponse(
        records=[
            MonitoringAttendanceItem(
                attendance_id=attendance.id,
                session_id=attendance.session_id,
                student_id=user.id,
                student_name=user.name,
                student_email=user.email,
                status=attendance.status,
                marked_at=attendance.marked_at,
            )
            for attendance, user in rows
        ]
    )
