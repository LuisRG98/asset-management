
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RequestItemCreate(BaseModel):
    material_id: uuid.UUID
    quantity_requested: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )
    notes: str | None = Field(default=None, max_length=1000)


class MaterialRequestCreate(BaseModel):
    purpose: str = Field(min_length=5, max_length=2000)
    items: list[RequestItemCreate] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def validate_unique_materials(self):
        material_ids = [item.material_id for item in self.items]

        if len(material_ids) != len(set(material_ids)):
            raise ValueError(
                "No puedes agregar el mismo material más de una vez"
            )

        return self

    @model_validator(mode="after")
    def validate_purpose(self):
        self.purpose = self.purpose.strip()

        if len(self.purpose) < 5:
            raise ValueError("Debes explicar el motivo de la solicitud")

        return self


class RequestDecision(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    rejection_reason: str | None = Field(
        default=None,
        min_length=3,
        max_length=1000,
    )

    @model_validator(mode="after")
    def validate_rejection(self):
        if self.decision == "REJECT":
            if not self.rejection_reason:
                raise ValueError(
                    "Debes indicar el motivo del rechazo"
                )

            self.rejection_reason = self.rejection_reason.strip()

        return self


class DeliveryItemCreate(BaseModel):
    request_item_id: uuid.UUID
    quantity_delivered: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )


class MaterialRequestDelivery(BaseModel):
    items: list[DeliveryItemCreate] = Field(min_length=1, max_length=50)
    notes: str | None = Field(default=None, max_length=1000)


class RequestItemResponse(BaseModel):
    id: uuid.UUID
    material_id: uuid.UUID
    material_code: str
    material_name: str
    unit: str
    quantity_requested: Decimal
    quantity_approved: Decimal | None
    quantity_delivered: Decimal
    notes: str | None

    model_config = ConfigDict(from_attributes=True)


class MaterialRequestResponse(BaseModel):
    id: uuid.UUID
    requester_id: uuid.UUID
    requester_name: str
    primary_supervisor_id: uuid.UUID | None
    alternate_supervisor_id: uuid.UUID | None
    approved_by_id: uuid.UUID | None
    approved_by_name: str | None
    status: str
    purpose: str
    rejection_reason: str | None
    created_at: datetime
    approved_at: datetime | None
    items: list[RequestItemResponse]

    model_config = ConfigDict(from_attributes=True)
