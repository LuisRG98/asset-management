
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.schemas.inventory import (
    InventoryMovementCreate,
    InventoryMovementResponse,
    InventoryResponse,
)
from app.services.inventory_service import (
    list_inventory,
    list_movements,
    register_movement,
)

router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"],
)


@router.get(
    "",
    response_model=list[InventoryResponse],
)
def get_inventory(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return list_inventory(db)


@router.post(
    "/movements",
    response_model=InventoryMovementResponse,
    status_code=201,
)
def create_inventory_movement(
    data: InventoryMovementCreate,
    db: Session = Depends(get_db),
    current_user=Depends(
        require_roles("ADMIN", "WAREHOUSE")
    ),
):
    return register_movement(db, data, current_user)


@router.get(
    "/movements",
    response_model=list[InventoryMovementResponse],
)
def get_inventory_movements(
    material_id: UUID | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(
        require_roles("ADMIN", "WAREHOUSE")
    ),
):
    return list_movements(
        db=db,
        material_id=material_id,
        skip=skip,
        limit=limit,
    )
