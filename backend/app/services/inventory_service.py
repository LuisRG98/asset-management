
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.models.material import Material
from app.schemas.inventory import InventoryMovementCreate


def list_inventory(db: Session):
    inventories = db.scalars(
        select(Inventory)
        .options(joinedload(Inventory.material))
        .order_by(Inventory.material_id)
    ).unique().all()

    return [
        {
            "material_id": item.material.id,
            "material_code": item.material.code,
            "material_name": item.material.name,
            "unit": item.material.unit,
            "quantity": item.quantity,
            "min_quantity": item.min_quantity,
            "low_stock": item.quantity <= item.min_quantity,
            "is_active": item.material.is_active,
        }
        for item in inventories
    ]


def register_movement(
    db: Session,
    data: InventoryMovementCreate,
    current_user,
):
    material = db.scalar(
        select(Material).where(
            Material.id == data.material_id
        )
    )

    if material is None:
        raise HTTPException(
            status_code=404,
            detail="Material no encontrado",
        )

    if not material.is_active:
        raise HTTPException(
            status_code=409,
            detail="No se pueden registrar movimientos para un material inactivo",
        )

    inventory = db.scalar(
        select(Inventory)
        .where(Inventory.material_id == data.material_id)
        .with_for_update()
    )

    if inventory is None:
        raise HTTPException(
            status_code=404,
            detail="No existe un registro de inventario para este material",
        )

    previous_quantity = inventory.quantity

    if data.movement_type == "ENTRY":
        new_quantity = previous_quantity + data.quantity

    elif data.movement_type == "EXIT":
        new_quantity = previous_quantity - data.quantity

    else:
        new_quantity = previous_quantity + data.quantity

    if new_quantity < Decimal("0.00"):
        raise HTTPException(
            status_code=409,
            detail=(
                "Stock insuficiente. "
                f"Disponible: {previous_quantity}"
            ),
        )

    movement = InventoryMovement(
        inventory_id=inventory.id,
        user_id=current_user.id,
        movement_type=data.movement_type,
        quantity=data.quantity,
        previous_quantity=previous_quantity,
        new_quantity=new_quantity,
        reason=data.reason.strip(),
    )

    try:
        inventory.quantity = new_quantity
        db.add(movement)
        db.commit()
        db.refresh(movement)

        return movement

    except Exception:
        db.rollback()
        raise


def list_movements(
    db: Session,
    material_id=None,
    skip: int = 0,
    limit: int = 50,
):
    statement = (
        select(InventoryMovement)
        .join(Inventory)
        .order_by(InventoryMovement.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    if material_id is not None:
        statement = statement.where(
            Inventory.material_id == material_id
        )

    return db.scalars(statement).all()
