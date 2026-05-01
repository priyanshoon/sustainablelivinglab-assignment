from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db import get_db
from src.models import Institution
from src.schemas import InstitutionCreateRequest, InstitutionResponse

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
