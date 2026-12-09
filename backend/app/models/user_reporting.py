
import uuid

from sqlalchemy import ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class UserReporting(Base):
    __tablename__ = "user_reporting"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    primary_supervisor_id: Mapped[
        uuid.UUID | None
    ] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    alternate_supervisor_id: Mapped[
        uuid.UUID | None
    ] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    secretary_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    employee = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="reporting",
    )

    primary_supervisor = relationship(
        "User",
        foreign_keys=[primary_supervisor_id],
    )

    alternate_supervisor = relationship(
        "User",
        foreign_keys=[alternate_supervisor_id],
    )

    secretary = relationship(
        "User",
        foreign_keys=[secretary_id],
    )
