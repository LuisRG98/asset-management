
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.schemas.material import (
    MaterialCreate,
    MaterialUpdate,
    MaterialResponse,
)
from app.services.material_service import (
    create_material,
    get_material,
    list_materials,
    update_material,
)

router = APIRouter(
    prefix="/materials",
    tags=["Materials"],
)


@router.post(
    "",
    response_model=MaterialResponse,
    status_code=201,
)
def create_material_endpoint(
    data: MaterialCreate,
    db: Session = Depends(get_db),
    current_user=Depends(
        require_roles("ADMIN", "WAREHOUSE")
    ),
):
    return create_material(db, data, current_user)


@router.get(
    "",
    response_model=list[MaterialResponse],
)
def list_materials_endpoint(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=True),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return list_materials(
        db=db,
        search=search,
        is_active=is_active,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{material_id}",
    response_model=MaterialResponse,
)
def get_material_endpoint(
    material_id: UUID,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return get_material(db, material_id)


@router.patch(
    "/{material_id}",
    response_model=MaterialResponse,
)
def update_material_endpoint(
    material_id: UUID,
    data: MaterialUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(
        require_roles("ADMIN", "WAREHOUSE")
    ),
):
    return update_material(db, material_id, data)
