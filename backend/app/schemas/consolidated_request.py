
import uuid
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ConsolidatedRequestCreate(BaseModel):
    request_ids: list[uuid.UUID] = Field(
        min_length=1,
        max_length=100,
    )
    purpose: str = Field(
        min_length=5,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_request_ids(self):
        if len(self.request_ids) != len(set(self.request_ids)):
            raise ValueError(
                "No puedes incluir una solicitud más de una vez."
            )

        self.purpose = self.purpose.strip()

        if len(self.purpose) < 5:
            raise ValueError(
                "Debes indicar el motivo de la consolidación."
            )

        return self


class ConsolidatedRequestDecision(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    rejection_reason: str | None = Field(
        default=None,
        min_length=3,
        max_length=1000,
    )

    @model_validator(mode="after")
    def validate_rejection_reason(self):
        if self.decision == "REJECT":
            if not self.rejection_reason:
                raise ValueError(
                    "Debes indicar el motivo del rechazo."
                )

            self.rejection_reason = self.rejection_reason.strip()

        return self
