from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.companies import service
from app.modules.companies.models import Company
from app.modules.companies.schemas import (
    CompanyCreateRequest,
    CompanyDetailResponse,
    CompanyListResponse,
    CompanyResponse,
    CompanyUpdateRequest,
)
from app.modules.users.models import User


class PrivateCompany(CompanyResponse):
    inn_or_requisites: str | None = None


router = APIRouter(prefix="/companies", tags=["Companies"])


@router.get("", response_model=CompanyListResponse)
def get_companies(
    q: str | None = Query(default=None, max_length=120),
    district: str | None = Query(default=None, max_length=120),
    owner_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> CompanyListResponse:
    return service.list_companies(
        db=db,
        q=q,
        district=district,
        owner_id=owner_id,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=PrivateCompany, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Company:
    return service.create_company(db, current_user, payload)


@router.get("/{company_id}", response_model=CompanyDetailResponse)
def get_company(
    company_id: int,
    db: Session = Depends(get_db),
) -> Company:
    return service.get_company_detail(db, company_id)


@router.patch("/{company_id}", response_model=PrivateCompany)
def patch_company(
    company_id: int,
    payload: CompanyUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Company:
    return service.update_company(db, company_id, current_user, payload)
