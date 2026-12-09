
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ConsolidatedRequest(Base):
    __tablename__ = "consolidated_requests"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    secretary_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    primary_supervisor_id: Mapped[
        uuid.UUID | None
    ] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    alternate_supervisor_id: Mapped[
        uuid.UUID | None
    ] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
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

    correction_reason: Mapped[str | None] = mapped_column(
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

    secretary = relationship(
        "User",
        foreign_keys=[secretary_id],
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
        "ConsolidatedRequestItem",
        back_populates="consolidated_request",
        cascade="all, delete-orphan",
    )


class ConsolidatedRequestItem(Base):
    __tablename__ = "consolidated_request_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    consolidated_request_id: Mapped[
        uuid.UUID
    ] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "consolidated_requests.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    request_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("request_items.id", ondelete="RESTRICT"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    consolidated_request = relationship(
        "ConsolidatedRequest",
        back_populates="items",
    )

    request_item = relationship(
        "RequestItem",
    )

    __table_args__ = (
        UniqueConstraint(
            "request_item_id",
            name="uq_consolidated_request_item",
        ),
    )
