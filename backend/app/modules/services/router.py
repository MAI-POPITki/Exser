from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.core.limits import rate_limit
from app.core.security import get_current_user
from app.modules.services import service
from app.modules.services.schemas import (
    ProviderType,
    ServiceCreateRequest,
    ServiceListResponse,
    ServiceResponse,
    ServiceSortBy,
    ServiceUpdateRequest,
)
from app.modules.users.models import User

router = APIRouter(prefix="/services", tags=["Services"])


@router.get("", response_model=ServiceListResponse)
def get_services(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    category_id: int | None = Query(default=None, ge=1),
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    provider_type: ProviderType | None = Query(default=None),
    district: str | None = Query(default=None, max_length=120),
    is_available: bool | None = Query(default=None),
    provider_user_id: int | None = Query(default=None, ge=1),
    company_id: int | None = Query(default=None, ge=1),
    near_lat: float | None = Query(default=None, ge=-90, le=90),
    near_lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float = Query(default=5, gt=0, le=200),
    sort_by: ServiceSortBy = Query(default="newest"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> ServiceListResponse:
    if q and get_settings().EMBEDDING_MODEL:
        rate_limit(request)
    if (near_lat is None) != (near_lon is None):
        raise BadRequestError("Укажите обе координаты для поиска рядом.")
    near = (
        (near_lat, near_lon, radius_km) if near_lat is not None and near_lon is not None else None
    )
    return service.list_services(
        db,
        q=q,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        provider_type=provider_type,
        district=district,
        is_available=is_available,
        provider_user_id=provider_user_id,
        company_id=company_id,
        sort_by=sort_by,
        near=near,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    payload: ServiceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ServiceResponse:
    return service.create_service(db, current_user, payload)


@router.get("/{service_id}", response_model=ServiceResponse)
def get_service(
    service_id: int,
    db: Session = Depends(get_db),
) -> ServiceResponse:
    return service.get_service(db, service_id)


@router.patch("/{service_id}", response_model=ServiceResponse)
def patch_service(
    service_id: int,
    payload: ServiceUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ServiceResponse:
    return service.update_service(db, service_id, current_user, payload)


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    service.delete_service(db, service_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
