
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class MaterialRequestAudit(Base):
    __tablename__ = "material_request_audit"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("material_requests.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    consolidated_request_id: Mapped[
        uuid.UUID | None
    ] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "consolidated_requests.id",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )

    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    before_data: Mapped[
        dict[str, Any] | None
    ] = mapped_column(
        JSONB,
        nullable=True,
    )

    after_data: Mapped[
        dict[str, Any] | None
    ] = mapped_column(
        JSONB,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    request = relationship(
        "MaterialRequest",
        foreign_keys=[request_id],
    )

    consolidated_request = relationship(
        "ConsolidatedRequest",
        foreign_keys=[consolidated_request_id],
    )

    actor = relationship(
        "User",
        foreign_keys=[actor_id],
    )

    __table_args__ = (
        CheckConstraint(
            """
            request_id IS NOT NULL
            OR consolidated_request_id IS NOT NULL
            """,
            name="ck_request_audit_has_reference",
        ),
    )
