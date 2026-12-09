
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    ConsolidatedRequest,
    ConsolidatedRequestItem,
    MaterialRequest,
    MaterialRequestAudit,
    RequestItem,
    RequestStatus,
    User,
    UserReporting,
)
from app.schemas.consolidated_request import (
    ConsolidatedRequestCreate,
    ConsolidatedRequestDecision,
)


def roles_of(user: User) -> set[str]:
    return {role.name for role in user.roles}


def available_supervisor(
    db: Session,
    supervisor_id,
) -> User | None:
    if supervisor_id is None:
        return None

    supervisor = db.scalar(
        select(User)
        .options(selectinload(User.roles))
        .where(User.id == supervisor_id)
    )

    if supervisor is None:
        return None

    roles = roles_of(supervisor)

    if (
        not supervisor.is_active
        or not supervisor.is_available_for_approvals
        or "SUPERVISOR" not in roles
        or "WAREHOUSE" in roles
    ):
        return None

    return supervisor


def consolidation_query():
    return (
        select(ConsolidatedRequest)
        .options(
            selectinload(ConsolidatedRequest.secretary),
            selectinload(ConsolidatedRequest.primary_supervisor),
            selectinload(ConsolidatedRequest.alternate_supervisor),
            selectinload(ConsolidatedRequest.approved_by),
            selectinload(ConsolidatedRequest.items)
            .selectinload(ConsolidatedRequestItem.request_item)
            .selectinload(RequestItem.material),
            selectinload(ConsolidatedRequest.items)
            .selectinload(ConsolidatedRequestItem.request_item)
            .selectinload(RequestItem.request)
            .selectinload(MaterialRequest.requester),
        )
    )


def consolidation_to_dict(
    consolidation: ConsolidatedRequest,
) -> dict:
    grouped_requests = {}

    for consolidated_item in consolidation.items:
        item = consolidated_item.request_item
        request = item.request

        request_key = str(request.id)

        if request_key not in grouped_requests:
            grouped_requests[request_key] = {
                "request_id": request.id,
                "requester_id": request.requester_id,
                "requester_name": request.requester.full_name,
                "purpose": request.purpose,
                "created_at": request.created_at,
                "items": [],
            }

        grouped_requests[request_key]["items"].append(
            {
                "request_item_id": item.id,
                "material_id": item.material_id,
                "material_code": item.material.code,
                "material_name": item.material.name,
                "unit": item.material.unit,
                "quantity_requested": item.quantity_requested,
                "quantity_approved": item.quantity_approved,
                "quantity_delivered": item.quantity_delivered,
                "notes": item.notes,
            }
        )

    return {
        "id": consolidation.id,
        "secretary_id": consolidation.secretary_id,
        "secretary_name": (
            consolidation.secretary.full_name
            if consolidation.secretary
            else None
        ),
        "primary_supervisor_id": consolidation.primary_supervisor_id,
        "alternate_supervisor_id": consolidation.alternate_supervisor_id,
        "approved_by_id": consolidation.approved_by_id,
        "approved_by_name": (
            consolidation.approved_by.full_name
            if consolidation.approved_by
            else None
        ),
        "status": consolidation.status,
        "purpose": consolidation.purpose,
        "rejection_reason": consolidation.rejection_reason,
        "correction_reason": consolidation.correction_reason,
        "created_at": consolidation.created_at,
        "approved_at": consolidation.approved_at,
        "requests": list(grouped_requests.values()),
    }


def get_secretary_reporting(
    db: Session,
    secretary: User,
) -> UserReporting:
    roles = roles_of(secretary)

    if "SECRETARY" not in roles or "WAREHOUSE" in roles:
        raise HTTPException(
            status_code=403,
            detail="Esta operación es exclusiva de Secretaría.",
        )

    reporting = db.scalar(
        select(UserReporting).where(
            UserReporting.user_id == secretary.id
        )
    )

    if reporting is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "La Secretaría no tiene supervisores asignados. "
                "Solicita al administrador que configure su dependencia."
            ),
        )

    primary = available_supervisor(
        db,
        reporting.primary_supervisor_id,
    )

    alternate = available_supervisor(
        db,
        reporting.alternate_supervisor_id,
    )

    if primary is None and alternate is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "No hay un supervisor disponible para aprobar "
                "la consolidación."
            ),
        )

    return reporting


def list_secretary_inbox(
    db: Session,
    current_user: User,
) -> list[dict]:
    roles = roles_of(current_user)

    if "SECRETARY" not in roles or "WAREHOUSE" in roles:
        raise HTTPException(
            status_code=403,
            detail="Solo Secretaría puede consultar esta bandeja.",
        )

    requests = db.scalars(
        select(MaterialRequest)
        .join(
            UserReporting,
            UserReporting.user_id == MaterialRequest.requester_id,
        )
        .options(
            selectinload(MaterialRequest.requester),
            selectinload(MaterialRequest.items)
            .selectinload(RequestItem.material),
        )
        .where(
            UserReporting.secretary_id == current_user.id,
            MaterialRequest.status
            == RequestStatus.PENDING_SECRETARY.value,
        )
        .order_by(MaterialRequest.created_at.asc())
    ).unique().all()

    from app.services.material_request_service import request_to_dict

    return [
        request_to_dict(request)
        for request in requests
    ]


def create_consolidation(
    db: Session,
    data: ConsolidatedRequestCreate,
    current_user: User,
) -> dict:
    reporting = get_secretary_reporting(
        db,
        current_user,
    )

    requests = db.scalars(
        select(MaterialRequest)
        .options(
            selectinload(MaterialRequest.requester),
            selectinload(MaterialRequest.items)
            .selectinload(RequestItem.material),
        )
        .where(
            MaterialRequest.id.in_(data.request_ids)
        )
        .with_for_update()
    ).unique().all()

    if len(requests) != len(data.request_ids):
        raise HTTPException(
            status_code=404,
            detail=(
                "Una o más solicitudes seleccionadas "
                "no existen."
            ),
        )

    for request in requests:
        if request.status != RequestStatus.PENDING_SECRETARY.value:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"La solicitud {str(request.id)[:8]} "
                    "ya fue procesada o no está pendiente de Secretaría."
                ),
            )

        assignment = db.scalar(
            select(UserReporting).where(
                UserReporting.user_id == request.requester_id
            )
        )

        if (
            assignment is None
            or assignment.secretary_id != current_user.id
        ):
            raise HTTPException(
                status_code=403,
                detail=(
                    "No puedes consolidar solicitudes que "
                    "pertenecen a otra Secretaría."
                ),
            )

    primary = available_supervisor(
        db,
        reporting.primary_supervisor_id,
    )

    alternate = available_supervisor(
        db,
        reporting.alternate_supervisor_id,
    )

    if primary is None and alternate is None:
        raise HTTPException(
            status_code=409,
            detail="No hay supervisores disponibles.",
        )

    consolidation = ConsolidatedRequest(
        secretary_id=current_user.id,
        primary_supervisor_id=reporting.primary_supervisor_id,
        alternate_supervisor_id=reporting.alternate_supervisor_id,
        status="PENDING_APPROVAL",
        purpose=data.purpose,
    )

    try:
        db.add(consolidation)
        db.flush()

        item_snapshot = []

        for request in requests:
            request.status = "IN_CONSOLIDATION"

            for item in request.items:
                consolidation.items.append(
                    ConsolidatedRequestItem(
                        request_item_id=item.id,
                    )
                )

                item_snapshot.append(
                    {
                        "request_id": str(request.id),
                        "request_item_id": str(item.id),
                        "requester": request.requester.full_name,
                        "material": item.material.name,
                        "quantity": str(item.quantity_requested),
                    }
                )

            db.add(
                MaterialRequestAudit(
                    request_id=request.id,
                    consolidated_request_id=consolidation.id,
                    actor_id=current_user.id,
                    event_type="ADDED_TO_CONSOLIDATION",
                    after_data={
                        "consolidation_id": str(consolidation.id),
                        "status": "IN_CONSOLIDATION",
                    },
                )
            )

        db.add(
            MaterialRequestAudit(
                consolidated_request_id=consolidation.id,
                actor_id=current_user.id,
                event_type="SECRETARY_SUBMITTED",
                reason=data.purpose,
                after_data={
                    "status": "PENDING_APPROVAL",
                    "requests": item_snapshot,
                    "primary_supervisor_id": (
                        str(reporting.primary_supervisor_id)
                        if reporting.primary_supervisor_id
                        else None
                    ),
                    "alternate_supervisor_id": (
                        str(reporting.alternate_supervisor_id)
                        if reporting.alternate_supervisor_id
                        else None
                    ),
                },
            )
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    saved = db.scalar(
        consolidation_query().where(
            ConsolidatedRequest.id == consolidation.id
        )
    )

    return consolidation_to_dict(saved)


def list_pending_consolidations(
    db: Session,
    current_user: User,
) -> list[dict]:
    roles = roles_of(current_user)

    if "SUPERVISOR" not in roles or "WAREHOUSE" in roles:
        raise HTTPException(
            status_code=403,
            detail="Solo un supervisor puede aprobar consolidaciones.",
        )

    pending = db.scalars(
        consolidation_query()
        .where(
            ConsolidatedRequest.status == "PENDING_APPROVAL"
        )
        .order_by(ConsolidatedRequest.created_at.asc())
    ).unique().all()

    eligible = []

    for consolidation in pending:
        if consolidation.secretary_id == current_user.id:
            continue

        primary = available_supervisor(
            db,
            consolidation.primary_supervisor_id,
        )

        alternate = available_supervisor(
            db,
            consolidation.alternate_supervisor_id,
        )

        # El principal tiene prioridad mientras esté disponible.
        if primary and primary.id == current_user.id:
            eligible.append(consolidation)
            continue

        # El alternativo actúa únicamente si el principal
        # no está disponible.
        if (
            primary is None
            and alternate
            and alternate.id == current_user.id
        ):
            eligible.append(consolidation)

    return [
        consolidation_to_dict(item)
        for item in eligible
    ]


def decide_consolidation(
    db: Session,
    consolidation_id,
    data: ConsolidatedRequestDecision,
    current_user: User,
) -> dict:
    consolidation = db.scalar(
        consolidation_query()
        .where(ConsolidatedRequest.id == consolidation_id)
        .with_for_update()
    )

    if consolidation is None:
        raise HTTPException(
            status_code=404,
            detail="Consolidación no encontrada.",
        )

    if consolidation.status != "PENDING_APPROVAL":
        raise HTTPException(
            status_code=409,
            detail="Esta consolidación ya fue procesada.",
        )

    if consolidation.secretary_id == current_user.id:
        raise HTTPException(
            status_code=403,
            detail="No puedes aprobar tu propia consolidación.",
        )

    roles = roles_of(current_user)

    if "SUPERVISOR" not in roles or "WAREHOUSE" in roles:
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos de supervisor.",
        )

    primary = available_supervisor(
        db,
        consolidation.primary_supervisor_id,
    )

    alternate = available_supervisor(
        db,
        consolidation.alternate_supervisor_id,
    )

    is_primary = (
        primary is not None
        and primary.id == current_user.id
    )

    is_alternate = (
        primary is None
        and alternate is not None
        and alternate.id == current_user.id
    )

    if not is_primary and not is_alternate:
        raise HTTPException(
            status_code=403,
            detail=(
                "No eres el supervisor autorizado para esta "
                "consolidación o no estás disponible."
            ),
        )

    now = datetime.now(timezone.utc)

    try:
        if data.decision == "REJECT":
            consolidation.status = "REJECTED"
            consolidation.rejection_reason = data.rejection_reason
            consolidation.approved_by_id = current_user.id
            consolidation.approved_at = now

            for consolidated_item in consolidation.items:
                request_item = consolidated_item.request_item
                request = request_item.request

                request.status = RequestStatus.REJECTED.value
                request.rejection_reason = data.rejection_reason
                request.approved_by_id = current_user.id
                request.approved_at = now

                db.add(
                    MaterialRequestAudit(
                        request_id=request.id,
                        consolidated_request_id=consolidation.id,
                        actor_id=current_user.id,
                        event_type="CONSOLIDATION_REJECTED",
                        reason=data.rejection_reason,
                        after_data={
                            "request_status": RequestStatus.REJECTED.value,
                        },
                    )
                )

        else:
            consolidation.status = "APPROVED"
            consolidation.approved_by_id = current_user.id
            consolidation.approved_at = now
            consolidation.rejection_reason = None

            for consolidated_item in consolidation.items:
                request_item = consolidated_item.request_item
                request = request_item.request

                request.status = RequestStatus.APPROVED.value
                request.approved_by_id = current_user.id
                request.approved_at = now
                request.rejection_reason = None

                # En esta primera versión el supervisor aprueba
                # las cantidades solicitadas por cada usuario.
                request_item.quantity_approved = (
                    request_item.quantity_requested
                )

                db.add(
                    MaterialRequestAudit(
                        request_id=request.id,
                        consolidated_request_id=consolidation.id,
                        actor_id=current_user.id,
                        event_type="CONSOLIDATION_APPROVED",
                        after_data={
                            "request_status": RequestStatus.APPROVED.value,
                            "quantity_approved": str(
                                request_item.quantity_approved
                            ),
                        },
                    )
                )

        db.add(
            MaterialRequestAudit(
                consolidated_request_id=consolidation.id,
                actor_id=current_user.id,
                event_type=(
                    "SUPERVISOR_APPROVED"
                    if data.decision == "APPROVE"
                    else "SUPERVISOR_REJECTED"
                ),
                reason=data.rejection_reason,
                after_data={
                    "status": consolidation.status,
                    "approved_by_id": str(current_user.id),
                    "approved_at": now.isoformat(),
                },
            )
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    saved = db.scalar(
        consolidation_query().where(
            ConsolidatedRequest.id == consolidation.id
        )
    )

    return consolidation_to_dict(saved)
