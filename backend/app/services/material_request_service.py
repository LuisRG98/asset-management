
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Inventory,
    InventoryMovement,
    Material,
    MaterialRequest,
    RequestItem,
    RequestStatus,
    User,
    UserReporting,
)
from app.schemas.material_request import (
    MaterialRequestCreate,
    MaterialRequestDelivery,
    RequestDecision,
)


def request_query():
    return (
        select(MaterialRequest)
        .options(
            selectinload(MaterialRequest.requester),
            selectinload(MaterialRequest.approved_by),
            selectinload(MaterialRequest.items).selectinload(
                RequestItem.material
            ),
        )
    )


def request_to_dict(request: MaterialRequest) -> dict:
    return {
        "id": request.id,
        "requester_id": request.requester_id,
        "requester_name": request.requester.full_name,
        "primary_supervisor_id": request.primary_supervisor_id,
        "alternate_supervisor_id": request.alternate_supervisor_id,
        "approved_by_id": request.approved_by_id,
        "approved_by_name": (
            request.approved_by.full_name
            if request.approved_by
            else None
        ),
        "status": request.status,
        "purpose": request.purpose,
        "rejection_reason": request.rejection_reason,
        "created_at": request.created_at,
        "approved_at": request.approved_at,
        "items": [
            {
                "id": item.id,
                "material_id": item.material_id,
                "material_code": item.material.code,
                "material_name": item.material.name,
                "unit": item.material.unit,
                "quantity_requested": item.quantity_requested,
                "quantity_approved": item.quantity_approved,
                "quantity_delivered": item.quantity_delivered,
                "notes": item.notes,
            }
            for item in request.items
        ],
    }


def get_request_or_404(
    db: Session,
    request_id,
) -> MaterialRequest:
    request = db.scalar(
        request_query().where(MaterialRequest.id == request_id)
    )

    if request is None:
        raise HTTPException(
            status_code=404,
            detail="Solicitud no encontrada",
        )

    return request


def get_available_supervisor(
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

    roles = {role.name for role in supervisor.roles}

    if (
        not supervisor.is_active
        or not supervisor.is_available_for_approvals
        or "SUPERVISOR" not in roles
        or "WAREHOUSE" in roles
    ):
        return None

    return supervisor


def create_material_request(
    db: Session,
    data: MaterialRequestCreate,
    current_user: User,
):
    reporting = db.scalar(
        select(UserReporting).where(
            UserReporting.user_id == current_user.id
        )
    )

    primary_id = (
        reporting.primary_supervisor_id
        if reporting
        else None
    )

    alternate_id = (
        reporting.alternate_supervisor_id
        if reporting
        else None
    )

    # Debe existir al menos un supervisor asignado.
    if primary_id is None and alternate_id is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "No tienes un supervisor asignado. "
                "Contacta al administrador para configurar tu dependencia."
            ),
        )

    # Si existe supervisor principal, debe estar disponible
    # o debe existir un alternativo disponible.
    primary = get_available_supervisor(db, primary_id)
    alternate = get_available_supervisor(db, alternate_id)

    if primary is None and alternate is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "No hay supervisores disponibles para aprobar "
                "tu solicitud actualmente."
            ),
        )

    material_ids = [item.material_id for item in data.items]

    materials = db.scalars(
        select(Material).where(
            Material.id.in_(material_ids),
            Material.is_active.is_(True),
        )
    ).all()

    materials_by_id = {material.id: material for material in materials}

    missing_ids = set(material_ids) - set(materials_by_id)

    if missing_ids:
        raise HTTPException(
            status_code=400,
            detail="Uno o más materiales no existen o están inactivos",
        )

    request = MaterialRequest(
        requester_id=current_user.id,
        primary_supervisor_id=primary_id,
        alternate_supervisor_id=alternate_id,
        status=RequestStatus.PENDING_APPROVAL.value,
        purpose=data.purpose,
    )

    for item_data in data.items:
        request.items.append(
            RequestItem(
                material_id=item_data.material_id,
                quantity_requested=item_data.quantity_requested,
                quantity_approved=None,
                quantity_delivered=Decimal("0.00"),
                notes=item_data.notes,
            )
        )

    try:
        db.add(request)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return request_to_dict(get_request_or_404(db, request.id))


def list_my_requests(
    db: Session,
    current_user: User,
):
    requests = db.scalars(
        request_query()
        .where(MaterialRequest.requester_id == current_user.id)
        .order_by(MaterialRequest.created_at.desc())
    ).unique().all()

    return [request_to_dict(item) for item in requests]


def list_pending_approvals(
    db: Session,
    current_user: User,
):
    roles = {role.name for role in current_user.roles}

    if "SUPERVISOR" not in roles or "WAREHOUSE" in roles:
        raise HTTPException(
            status_code=403,
            detail="Solo un supervisor puede aprobar solicitudes",
        )

    requests = db.scalars(
        request_query()
        .where(
            MaterialRequest.status
            == RequestStatus.PENDING_APPROVAL.value
        )
        .order_by(MaterialRequest.created_at.asc())
    ).unique().all()

    eligible = []

    for request in requests:
        if request.requester_id == current_user.id:
            continue

        primary = get_available_supervisor(
            db,
            request.primary_supervisor_id,
        )

        alternate = get_available_supervisor(
            db,
            request.alternate_supervisor_id,
        )

        # El principal tiene prioridad siempre que esté disponible.
        if primary and primary.id == current_user.id:
            eligible.append(request)
            continue

        # El alternativo solo puede actuar cuando el principal
        # no está disponible.
        if (
            primary is None
            and alternate
            and alternate.id == current_user.id
        ):
            eligible.append(request)

    return [request_to_dict(item) for item in eligible]


def decide_request(
    db: Session,
    request_id,
    data: RequestDecision,
    current_user: User,
):
    request = get_request_or_404(db, request_id)

    if request.status != RequestStatus.PENDING_APPROVAL.value:
        raise HTTPException(
            status_code=409,
            detail="Esta solicitud ya fue procesada",
        )

    if request.requester_id == current_user.id:
        raise HTTPException(
            status_code=403,
            detail="No puedes aprobar o rechazar tu propia solicitud",
        )

    roles = {role.name for role in current_user.roles}

    if "SUPERVISOR" not in roles or "WAREHOUSE" in roles:
        raise HTTPException(
            status_code=403,
            detail="No tienes permisos de supervisor",
        )

    primary = get_available_supervisor(
        db,
        request.primary_supervisor_id,
    )

    alternate = get_available_supervisor(
        db,
        request.alternate_supervisor_id,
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
                "No eres el supervisor autorizado para esta solicitud "
                "o no estás disponible para aprobar."
            ),
        )

    if data.decision == "REJECT":
        request.status = RequestStatus.REJECTED.value
        request.rejection_reason = data.rejection_reason
        request.approved_by_id = current_user.id
        request.approved_at = datetime.now(timezone.utc)

    else:
        request.status = RequestStatus.APPROVED.value
        request.approved_by_id = current_user.id
        request.approved_at = datetime.now(timezone.utc)
        request.rejection_reason = None

        for item in request.items:
            item.quantity_approved = item.quantity_requested

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return request_to_dict(get_request_or_404(db, request.id))


def list_warehouse_requests(db: Session):
    requests = db.scalars(
        request_query()
        .where(
            MaterialRequest.status.in_([
                RequestStatus.APPROVED.value,
                RequestStatus.PARTIALLY_DELIVERED.value,
            ])
        )
        .order_by(MaterialRequest.approved_at.asc())
    ).unique().all()

    return [request_to_dict(item) for item in requests]


def deliver_materials(
    db: Session,
    request_id,
    data: MaterialRequestDelivery,
    current_user: User,
):
    request = get_request_or_404(db, request_id)

    if request.status not in (
        RequestStatus.APPROVED.value,
        RequestStatus.PARTIALLY_DELIVERED.value,
    ):
        raise HTTPException(
            status_code=409,
            detail="La solicitud no está pendiente de entrega",
        )

    request_items = {
        item.id: item
        for item in request.items
    }

    delivery_ids = [
        item.request_item_id
        for item in data.items
    ]

    if len(delivery_ids) != len(set(delivery_ids)):
        raise HTTPException(
            status_code=400,
            detail="No repitas un mismo artículo en la entrega",
        )

    inventory_changes = []

    # Validamos y bloqueamos todo antes de modificar existencias.
    for delivery in data.items:
        request_item = request_items.get(delivery.request_item_id)

        if request_item is None:
            raise HTTPException(
                status_code=400,
                detail="El artículo no pertenece a esta solicitud",
            )

        approved = request_item.quantity_approved or Decimal("0.00")
        remaining = approved - request_item.quantity_delivered

        if delivery.quantity_delivered > remaining:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"La cantidad a entregar supera lo aprobado "
                    f"para {request_item.material.name}. "
                    f"Pendiente: {remaining}"
                ),
            )

        inventory = db.scalar(
            select(Inventory)
            .where(Inventory.material_id == request_item.material_id)
            .with_for_update()
        )

        if inventory is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"No existe inventario para "
                    f"{request_item.material.name}"
                ),
            )

        if inventory.quantity < delivery.quantity_delivered:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Stock insuficiente para "
                    f"{request_item.material.name}. "
                    f"Disponible: {inventory.quantity}"
                ),
            )

        inventory_changes.append(
            (request_item, inventory, delivery.quantity_delivered)
        )

    # Aplicamos los cambios y registramos movimientos.
    for request_item, inventory, quantity in inventory_changes:
        previous_quantity = inventory.quantity
        new_quantity = previous_quantity - quantity

        inventory.quantity = new_quantity
        request_item.quantity_delivered += quantity

        reason = (
            f"Entrega de solicitud {request.id}. "
            f"Solicitante: {request.requester.full_name}."
        )

        if data.notes:
            reason += f" Observaciones: {data.notes.strip()}"

        
        db.add(
            InventoryMovement(
                inventory_id=inventory.id,
                user_id=current_user.id,
                request_id=request.id,
                request_item_id=request_item.id,
                movement_type="EXIT",
                quantity=quantity,
                previous_quantity=previous_quantity,
                new_quantity=new_quantity,
                reason=reason,
            )
        )


    all_delivered = all(
        item.quantity_delivered == (item.quantity_approved or Decimal("0.00"))
        for item in request.items
    )

    request.status = (
        RequestStatus.DELIVERED.value
        if all_delivered
        else RequestStatus.PARTIALLY_DELIVERED.value
    )

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return request_to_dict(get_request_or_404(db, request.id))
