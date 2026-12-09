
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    ConsolidatedRequest,
    ConsolidatedRequestItem,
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


def get_user_roles(user: User) -> set[str]:
    return {role.name for role in user.roles}


def get_assigned_secretary(
    db: Session,
    user_id,
) -> User:
    reporting = db.scalar(
        select(UserReporting).where(
            UserReporting.user_id == user_id
        )
    )

    if reporting is None or reporting.secretary_id is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "No tienes una Secretaría asignada. "
                "Contacta al administrador para configurar tu dependencia."
            ),
        )

    secretary = db.scalar(
        select(User)
        .options(selectinload(User.roles))
        .where(User.id == reporting.secretary_id)
    )

    if secretary is None or not secretary.is_active:
        raise HTTPException(
            status_code=409,
            detail="La Secretaría asignada no está activa.",
        )

    roles = get_user_roles(secretary)

    if "SECRETARY" not in roles or "WAREHOUSE" in roles:
        raise HTTPException(
            status_code=409,
            detail="La Secretaría asignada no tiene un rol válido.",
        )

    return secretary


def create_material_request(
    db: Session,
    data: MaterialRequestCreate,
    current_user: User,
):
    # La solicitud necesita una Secretaría asignada.
    # No se consulta el supervisor del solicitante para aprobarla.
    get_assigned_secretary(db, current_user.id)

    material_ids = [item.material_id for item in data.items]

    materials = db.scalars(
        select(Material).where(
            Material.id.in_(material_ids),
            Material.is_active.is_(True),
        )
    ).all()

    materials_by_id = {
        material.id: material
        for material in materials
    }

    missing_ids = set(material_ids) - set(materials_by_id)

    if missing_ids:
        raise HTTPException(
            status_code=400,
            detail="Uno o más materiales no existen o están inactivos.",
        )

    request = MaterialRequest(
        requester_id=current_user.id,
        status=RequestStatus.PENDING_SECRETARY.value,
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
        db.flush()

        from app.models import MaterialRequestAudit

        db.add(
            MaterialRequestAudit(
                request_id=request.id,
                actor_id=current_user.id,
                event_type="REQUEST_CREATED",
                after_data={
                    "status": RequestStatus.PENDING_SECRETARY.value,
                    "purpose": data.purpose,
                    "items": [
                        {
                            "material_id": str(item.material_id),
                            "quantity_requested": str(
                                item.quantity_requested
                            ),
                        }
                        for item in request.items
                    ],
                },
            )
        )

        db.commit()
    except Exception:
        db.rollback()
        raise

    return request_to_dict(
        get_request_or_404(db, request.id)
    )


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


def list_warehouse_requests(db: Session):
    # Una solicitud solo puede llegar a Almacenes si está aprobada
    # y todos sus artículos están vinculados a una consolidación aprobada.
    statement = (
        request_query()
        .join(
            RequestItem,
            RequestItem.request_id == MaterialRequest.id,
        )
        .join(
            ConsolidatedRequestItem,
            ConsolidatedRequestItem.request_item_id == RequestItem.id,
        )
        .join(
            ConsolidatedRequest,
            ConsolidatedRequest.id
            == ConsolidatedRequestItem.consolidated_request_id,
        )
        .where(
            ConsolidatedRequest.status.in_(
                ["APPROVED", "SENT_TO_WAREHOUSE", "COMPLETED"]
            ),
            MaterialRequest.status.in_(
                [
                    RequestStatus.APPROVED.value,
                    RequestStatus.PARTIALLY_DELIVERED.value,
                ]
            ),
        )
        .order_by(MaterialRequest.approved_at.asc())
    )

    requests = db.scalars(statement).unique().all()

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
            detail="La solicitud no está pendiente de entrega.",
        )

    # Verificación adicional: no basta con que el estado individual
    # diga APPROVED. Debe estar dentro de una consolidación aprobada.
    approved_consolidation = db.scalar(
        select(ConsolidatedRequest.id)
        .join(
            ConsolidatedRequestItem,
            ConsolidatedRequestItem.consolidated_request_id
            == ConsolidatedRequest.id,
        )
        .join(
            RequestItem,
            RequestItem.id
            == ConsolidatedRequestItem.request_item_id,
        )
        .where(
            RequestItem.request_id == request.id,
            ConsolidatedRequest.status.in_(
                ["APPROVED", "SENT_TO_WAREHOUSE", "COMPLETED"]
            ),
        )
        .limit(1)
    )

    if approved_consolidation is None:
        raise HTTPException(
            status_code=403,
            detail=(
                "Esta solicitud no pertenece a una consolidación "
                "aprobada por Supervisión."
            ),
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
            detail="No repitas un mismo artículo en la entrega.",
        )

    inventory_changes = []

    # Primero validar todos los artículos y bloquear existencias.
    for delivery in data.items:
        request_item = request_items.get(delivery.request_item_id)

        if request_item is None:
            raise HTTPException(
                status_code=400,
                detail="El artículo no pertenece a esta solicitud.",
            )

        approved = (
            request_item.quantity_approved
            or Decimal("0.00")
        )

        remaining = approved - request_item.quantity_delivered

        if delivery.quantity_delivered > remaining:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"La cantidad supera lo aprobado para "
                    f"{request_item.material.name}. "
                    f"Pendiente: {remaining}"
                ),
            )

        inventory = db.scalar(
            select(Inventory)
            .where(
                Inventory.material_id == request_item.material_id
            )
            .with_for_update()
        )

        if inventory is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"No existe inventario para "
                    f"{request_item.material.name}."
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
            (
                request_item,
                inventory,
                delivery.quantity_delivered,
            )
        )

    # Aplicar cambios y registrar movimientos.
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
        item.quantity_delivered
        == (item.quantity_approved or Decimal("0.00"))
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

    return request_to_dict(
        get_request_or_404(db, request.id)
    )
