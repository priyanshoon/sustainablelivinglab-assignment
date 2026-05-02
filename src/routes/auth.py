from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Institution, User, UserRole
from src.schemas import (
    AuthResponse,
    LoginRequest,
    MonitoringTokenRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from src.security import create_access_token, create_monitoring_token, get_current_user, hash_password, verify_password
from src.config import settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)) -> AuthResponse:
    existing_user = db.scalar(select(User).where(User.email == payload.email))
    if existing_user:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    role_requires_no_institution = {
        UserRole.programme_manager,
        UserRole.monitoring_officer,
    }

    if payload.role in role_requires_no_institution and payload.institution_id is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="institution_id must be null for this role",
        )

    if payload.institution_id is not None and payload.role not in role_requires_no_institution:
        institution = db.scalar(select(Institution).where(Institution.id == payload.institution_id))
        if not institution:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found")

    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        institution_id=payload.institution_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user_id=user.id, role=user.role.value)
    return AuthResponse(user=UserResponse.model_validate(user), token=TokenResponse(access_token=token))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(user_id=user.id, role=user.role.value)
    return TokenResponse(access_token=token)


@router.post("/monitoring-token", response_model=TokenResponse)
def get_monitoring_token(
    payload: MonitoringTokenRequest,
    current_user: User = Depends(get_current_user),
) -> TokenResponse:
    if current_user.role != UserRole.monitoring_officer:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid role")

    if payload.key != settings.monitoring_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")

    token = create_monitoring_token(
        user_id=current_user.id,
        role=current_user.role.value,
    )
    return TokenResponse(access_token=token)
