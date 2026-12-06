
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Role(Base):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(
        String(30),
        primary_key=True,
    )

    description: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    users = relationship(
        "User",
        secondary="user_roles",
        back_populates="roles",
    )
