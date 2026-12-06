
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.material import Material
from app.models.inventory import Inventory
from app.models.inventory_movement import InventoryMovement
from app.schemas.material import MaterialCreate, MaterialUpdate


def material_to_response(material: Material) -> dict:
    inventory = material.inventory

    quantity = (
        inventory.quantity
        if inventory is not None
        else Decimal("0.00")
    )

    min_quantity = (
        inventory.min_quantity
        if inventory is not None
        else Decimal("0.00")
    )

    return {
        "id": material.id,
        "code": material.code,
        "name": material.name,
        "description": material.description,
        "unit": material.unit,
        "is_active": material.is_active,
        "created_at": material.created_at,
        "updated_at": material.updated_at,
        "quantity": quantity,
        "min_quantity": min_quantity,
        "low_stock": quantity <= min_quantity,
    }


def create_material(
    db: Session,
    data: MaterialCreate,
    current_user,
):
    existing = db.scalar(
        select(Material).where(Material.code == data.code)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un material con ese código",
        )

    material = Material(
        code=data.code,
        name=data.name,
        description=data.description,
        unit=data.unit,
        is_active=True,
    )

    try:
        db.add(material)
        db.flush()

        inventory = Inventory(
            material_id=material.id,
            quantity=data.initial_quantity,
            min_quantity=data.min_quantity,
        )

        db.add(inventory)
        db.flush()

        if data.initial_quantity > 0:
            db.add(
                InventoryMovement(
                    inventory_id=inventory.id,
                    user_id=current_user.id,
                    movement_type="ENTRY",
                    quantity=data.initial_quantity,
                    previous_quantity=Decimal("0.00"),
                    new_quantity=data.initial_quantity,
                    reason="Stock inicial del material",
                )
            )

        db.commit()

        return get_material(db, material.id)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="No se pudo crear el material. Verifica que el código no esté duplicado.",
        )


def get_material(db: Session, material_id):
    material = db.scalar(
        select(Material)
        .options(joinedload(Material.inventory))
        .where(Material.id == material_id)
    )

    if material is None:
        raise HTTPException(
            status_code=404,
            detail="Material no encontrado",
        )

    return material_to_response(material)


def list_materials(
    db: Session,
    search: str | None = None,
    is_active: bool | None = True,
    skip: int = 0,
    limit: int = 20,
):
    statement = (
        select(Material)
        .options(joinedload(Material.inventory))
    )

    if search:
        search_term = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                Material.code.ilike(search_term),
                Material.name.ilike(search_term),
            )
        )

    if is_active is not None:
        statement = statement.where(
            Material.is_active == is_active
        )

    statement = (
        statement
        .order_by(Material.name.asc())
        .offset(skip)
        .limit(limit)
    )

    materials = db.scalars(statement).unique().all()

    return [
        material_to_response(material)
        for material in materials
    ]


def update_material(
    db: Session,
    material_id,
    data: MaterialUpdate,
):
    material = db.scalar(
        select(Material)
        .options(joinedload(Material.inventory))
        .where(Material.id == material_id)
    )

    if material is None:
        raise HTTPException(
            status_code=404,
            detail="Material no encontrado",
        )

    changes = data.model_dump(exclude_unset=True)

    if "min_quantity" in changes:
        new_min_quantity = changes.pop("min_quantity")

        if new_min_quantity is None:
            raise HTTPException(
                status_code=422,
                detail="El stock mínimo no puede ser nulo",
            )

        if material.inventory is None:
            material.inventory = Inventory(
                quantity=Decimal("0.00"),
                min_quantity=new_min_quantity,
            )
        else:
            material.inventory.min_quantity = new_min_quantity

    for field, value in changes.items():
        if value is None and field != "description":
            raise HTTPException(
                status_code=422,
                detail=f"El campo {field} no puede ser nulo",
            )

        setattr(material, field, value)

    try:
        db.commit()
        return get_material(db, material_id)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="El código del material ya está registrado",
        )
