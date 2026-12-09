
import uuid
from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RequestStatus(str, Enum):
    PENDING_SECRETARY = "PENDING_SECRETARY"
    IN_CONSOLIDATION = "IN_CONSOLIDATION"
    CONSOLIDATED = "CONSOLIDATED"
    CORRECTION_REQUESTED = "CORRECTION_REQUESTED"

    # Estados del flujo anterior y de entrega.
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PARTIALLY_DELIVERED = "PARTIALLY_DELIVERED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class MaterialRequest(Base):
    __tablename__ = "material_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    requester_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    primary_supervisor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    alternate_supervisor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default=RequestStatus.PENDING_SECRETARY.value,
        nullable=False,
        index=True,
    )

    purpose: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rejection_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    requester = relationship(
        "User",
        foreign_keys=[requester_id],
    )

    primary_supervisor = relationship(
        "User",
        foreign_keys=[primary_supervisor_id],
    )

    alternate_supervisor = relationship(
        "User",
        foreign_keys=[alternate_supervisor_id],
    )

    approved_by = relationship(
        "User",
        foreign_keys=[approved_by_id],
    )

    items = relationship(
        "RequestItem",
        back_populates="request",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ("
            "'PENDING_APPROVAL', "
            "'PENDING_SECRETARY', "
            "'IN_CONSOLIDATION', "
            "'CONSOLIDATED', "
            "'CORRECTION_REQUESTED', "
            "'APPROVED', "
            "'REJECTED', "
            "'PARTIALLY_DELIVERED', "
            "'DELIVERED', "
            "'CANCELLED'"
            ")",
            name="ck_material_request_status",
        ),
    )


class RequestItem(Base):
    __tablename__ = "request_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("material_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    material_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("materials.id", ondelete="RESTRICT"),
        nullable=False,
    )

    quantity_requested: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    quantity_approved: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )

    quantity_delivered: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0"),
        nullable=False,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    request = relationship(
        "MaterialRequest",
        back_populates="items",
    )

    material = relationship(
        "Material",
        back_populates="request_items",
    )

    __table_args__ = (
        CheckConstraint(
            "quantity_requested > 0",
            name="ck_request_item_quantity_requested_positive",
        ),
        CheckConstraint(
            "quantity_approved IS NULL OR quantity_approved >= 0",
            name="ck_request_item_quantity_approved_nonnegative",
        ),
        CheckConstraint(
            "quantity_delivered >= 0",
            name="ck_request_item_quantity_delivered_nonnegative",
        ),
    )
