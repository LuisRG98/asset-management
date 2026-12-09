
import uuid
from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


ALLOWED_ROLES = {
    "ADMIN",
    "EMPLOYEE",
    "SUPERVISOR",
    "WAREHOUSE",
    "SECRETARY",
}


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    roles: list[str] = Field(min_length=1)

    primary_supervisor_id: uuid.UUID | None = None
    alternate_supervisor_id: uuid.UUID | None = None
    secretary_id: uuid.UUID | None = None

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = " ".join(value.strip().split())

        if not value:
            raise ValueError("El nombre es obligatorio")

        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("roles")
    @classmethod
    def validate_roles(cls, values: list[str]) -> list[str]:
        normalized = list(
            dict.fromkeys(role.strip().upper() for role in values)
        )

        if not normalized:
            raise ValueError("Debe asignarse al menos un rol")

        invalid_roles = set(normalized) - ALLOWED_ROLES

        if invalid_roles:
            raise ValueError(
                f"Roles no válidos: {sorted(invalid_roles)}"
            )

        if "WAREHOUSE" in normalized and "SUPERVISOR" in normalized:
            raise ValueError(
                "WAREHOUSE y SUPERVISOR son roles incompatibles"
            )

        if "WAREHOUSE" in normalized and "SECRETARY" in normalized:
            raise ValueError(
                "WAREHOUSE y SECRETARY son roles incompatibles"
            )

        return normalized

    @model_validator(mode="after")
    def validate_supervisors(self):
        primary = self.primary_supervisor_id
        alternate = self.alternate_supervisor_id

        if primary and alternate and primary == alternate:
            raise ValueError(
                "El supervisor alternativo debe ser diferente "
                "del supervisor principal"
            )

        return self


class UserUpdate(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
    )
    email: EmailStr | None = None
    roles: list[str] | None = None

    primary_supervisor_id: uuid.UUID | None = None
    alternate_supervisor_id: uuid.UUID | None = None
    secretary_id: uuid.UUID | None = None

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None

        normalized = " ".join(value.strip().split())

        if not normalized:
            raise ValueError("El nombre no puede estar vacío")

        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        if value is None:
            return None

        return str(value).strip().lower()

    @field_validator("roles")
    @classmethod
    def validate_roles(
        cls,
        values: list[str] | None,
    ) -> list[str] | None:
        if values is None:
            return None

        normalized = list(
            dict.fromkeys(role.strip().upper() for role in values)
        )

        invalid_roles = set(normalized) - ALLOWED_ROLES

        if invalid_roles:
            raise ValueError(
                f"Roles no válidos: {sorted(invalid_roles)}"
            )

        if "WAREHOUSE" in normalized and "SUPERVISOR" in normalized:
            raise ValueError(
                "WAREHOUSE y SUPERVISOR son roles incompatibles"
            )

        if "WAREHOUSE" in normalized and "SECRETARY" in normalized:
            raise ValueError(
                "WAREHOUSE y SECRETARY son roles incompatibles"
            )

        return normalized


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserApprovalAvailabilityUpdate(BaseModel):
    is_available_for_approvals: bool


class UserResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr
    is_active: bool
    is_available_for_approvals: bool
    must_change_password: bool
    roles: list[str]

    primary_supervisor_id: uuid.UUID | None
    alternate_supervisor_id: uuid.UUID | None
    secretary_id: uuid.UUID | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserCreatedResponse(UserResponse):
    temporary_password: str
