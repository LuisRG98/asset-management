
"""link inventory movements to material request deliveries

Revision ID: 4d8e1f6a9b20
Revises: 2c7f9a4d6b10
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "4d8e1f6a9b20"
down_revision = "2c7f9a4d6b10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "inventory_movements",
        sa.Column(
            "request_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )

    op.add_column(
        "inventory_movements",
        sa.Column(
            "request_item_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_inventory_movements_request",
        "inventory_movements",
        "material_requests",
        ["request_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_foreign_key(
        "fk_inventory_movements_request_item",
        "inventory_movements",
        "request_items",
        ["request_item_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_index(
        "ix_inventory_movements_request_id",
        "inventory_movements",
        ["request_id"],
    )

    op.create_index(
        "ix_inventory_movements_request_item_id",
        "inventory_movements",
        ["request_item_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_inventory_movements_request_item_id",
        table_name="inventory_movements",
    )

    op.drop_index(
        "ix_inventory_movements_request_id",
        table_name="inventory_movements",
    )

    op.drop_constraint(
        "fk_inventory_movements_request_item",
        "inventory_movements",
        type_="foreignkey",
    )

    op.drop_constraint(
        "fk_inventory_movements_request",
        "inventory_movements",
        type_="foreignkey",
    )

    op.drop_column(
        "inventory_movements",
        "request_item_id",
    )

    op.drop_column(
        "inventory_movements",
        "request_id",
    )
