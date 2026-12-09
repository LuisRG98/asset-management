
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import User
from app.schemas.consolidated_request import (
    ConsolidatedRequestCreate,
    ConsolidatedRequestDecision,
)
from app.services.consolidated_request_service import (
    create_consolidation,
    decide_consolidation,
    list_pending_consolidations,
    list_secretary_inbox,
)


router = APIRouter(
    prefix="/consolidations",
    tags=["Consolidations"],
)


@router.get("/secretary/inbox")
def get_secretary_inbox(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SECRETARY")
    ),
):
    return list_secretary_inbox(
        db=db,
        current_user=current_user,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
)
def create_secretary_consolidation(
    data: ConsolidatedRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SECRETARY")
    ),
):
    return create_consolidation(
        db=db,
        data=data,
        current_user=current_user,
    )


@router.get("/supervisor/pending")
def get_supervisor_pending_consolidations(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SUPERVISOR")
    ),
):
    return list_pending_consolidations(
        db=db,
        current_user=current_user,
    )


@router.patch("/{consolidation_id}/decision")
def process_consolidation_decision(
    consolidation_id: UUID,
    data: ConsolidatedRequestDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SUPERVISOR")
    ),
):
    return decide_consolidation(
        db=db,
        consolidation_id=consolidation_id,
        data=data,
        current_user=current_user,
    )
