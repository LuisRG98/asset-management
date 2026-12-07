
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models import User
from app.schemas.material_request import (
    MaterialRequestCreate,
    MaterialRequestDelivery,
    MaterialRequestResponse,
    RequestDecision,
)
from app.services.material_request_service import (
    create_material_request,
    decide_request,
    deliver_materials,
    list_my_requests,
    list_pending_approvals,
    list_warehouse_requests,
)

router = APIRouter(
    prefix="/material-requests",
    tags=["Material Requests"],
)


@router.post(
    "",
    response_model=MaterialRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_request(
    data: MaterialRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_material_request(
        db=db,
        data=data,
        current_user=current_user,
    )


@router.get(
    "/mine",
    response_model=list[MaterialRequestResponse],
)
def get_my_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_my_requests(
        db=db,
        current_user=current_user,
    )


@router.get(
    "/pending-approval",
    response_model=list[MaterialRequestResponse],
)
def get_pending_approvals(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SUPERVISOR")
    ),
):
    return list_pending_approvals(
        db=db,
        current_user=current_user,
    )


@router.patch(
    "/{request_id}/decision",
    response_model=MaterialRequestResponse,
)
def process_request_decision(
    request_id: UUID,
    data: RequestDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SUPERVISOR")
    ),
):
    return decide_request(
        db=db,
        request_id=request_id,
        data=data,
        current_user=current_user,
    )


@router.get(
    "/warehouse",
    response_model=list[MaterialRequestResponse],
)
def get_warehouse_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("ADMIN", "WAREHOUSE")
    ),
):
    return list_warehouse_requests(db)


@router.post(
    "/{request_id}/deliveries",
    response_model=MaterialRequestResponse,
)
def register_delivery(
    request_id: UUID,
    data: MaterialRequestDelivery,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("ADMIN", "WAREHOUSE")
    ),
):
    return deliver_materials(
        db=db,
        request_id=request_id,
        data=data,
        current_user=current_user,
    )
