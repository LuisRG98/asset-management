
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class InventoryMovementCreate(BaseModel):
    material_id: uuid.UUID
    movement_type: Literal["ENTRY", "EXIT", "ADJUSTMENT"]
    quantity: Decimal = Field(
        max_digits=12,
        decimal_places=2,
    )
    reason: str = Field(min_length=3, max_length=1000)

    @model_validator(mode="after")
    def validate_quantity(self):
        if self.movement_type in ("ENTRY", "EXIT"):
            if self.quantity <= 0:
                raise ValueError(
                    "La cantidad debe ser mayor a cero"
                )

        if self.movement_type == "ADJUSTMENT":
            if self.quantity == 0:
                raise ValueError(
                    "El ajuste no puede ser cero"
                )

        return self


class InventoryMovementResponse(BaseModel):
    id: uuid.UUID
    inventory_id: uuid.UUID
    user_id: uuid.UUID
    movement_type: str
    quantity: Decimal
    previous_quantity: Decimal
    new_quantity: Decimal
    reason: str
    created_at: datetime

    model_config = {"from_attributes": True}


class InventoryResponse(BaseModel):
    material_id: uuid.UUID
    material_code: str
    material_name: str
    unit: str
    quantity: Decimal
    min_quantity: Decimal
    low_stock: bool
    is_active: bool
