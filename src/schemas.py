from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from src.models import AttendanceStatus, UserRole


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
    institution_id: int | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class MonitoringTokenRequest(BaseModel):
    key: str = Field(min_length=8, max_length=255)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: UserRole
    institution_id: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuthResponse(BaseModel):
    user: UserResponse
    token: TokenResponse


class BatchCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    institution_id: int


class BatchResponse(BaseModel):
    id: int
    name: str
    institution_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BatchInviteResponse(BaseModel):
    id: int
    batch_id: int
    token: str
    created_by: int
    expires_at: datetime
    used: bool

    model_config = ConfigDict(from_attributes=True)


class JoinBatchRequest(BaseModel):
    token: str = Field(min_length=12, max_length=255)


class JoinBatchResponse(BaseModel):
    batch_id: int
    student_id: int
    message: str


class InstitutionCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)


class InstitutionResponse(BaseModel):
    id: int
    name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SessionCreateRequest(BaseModel):
    batch_id: int
    title: str = Field(min_length=2, max_length=255)
    date: date
    start_time: time
    end_time: time


class SessionResponse(BaseModel):
    id: int
    batch_id: int
    trainer_id: int
    title: str
    date: date
    start_time: time
    end_time: time
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AttendanceMarkRequest(BaseModel):
    session_id: int
    status: AttendanceStatus


class AttendanceResponse(BaseModel):
    id: int
    session_id: int
    student_id: int
    status: AttendanceStatus
    marked_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SessionAttendanceItem(BaseModel):
    student_id: int
    student_name: str
    student_email: EmailStr
    status: AttendanceStatus
    marked_at: datetime


class SessionAttendanceResponse(BaseModel):
    session_id: int
    attendance: list[SessionAttendanceItem]


class BatchSummaryResponse(BaseModel):
    batch_id: int
    total_sessions: int
    total_students: int
    total_records: int
    present_count: int
    absent_count: int
    late_count: int


class InstitutionSummaryResponse(BaseModel):
    institution_id: int
    total_batches: int
    total_sessions: int
    total_students: int
    total_records: int
    present_count: int
    absent_count: int
    late_count: int


class ProgrammeSummaryResponse(BaseModel):
    total_institutions: int
    total_batches: int
    total_sessions: int
    total_students: int
    total_records: int
    present_count: int
    absent_count: int
    late_count: int


class MonitoringAttendanceItem(BaseModel):
    attendance_id: int
    session_id: int
    student_id: int
    student_name: str
    student_email: EmailStr
    status: AttendanceStatus
    marked_at: datetime


class MonitoringAttendanceResponse(BaseModel):
    records: list[MonitoringAttendanceItem]
