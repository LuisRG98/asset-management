"""secretary and request consolidation

Revision ID: 2c7f9a4d6b10
Revises: 101a362685d0
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "2c7f9a4d6b10"
down_revision = "101a362685d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Nuevo rol del sistema.
    roles_table = sa.table(
        "roles",
        sa.column("name", sa.String(length=30)),
        sa.column("description", sa.String(length=150)),
    )

    op.bulk_insert(
        roles_table,
        [
            {
                "name": "SECRETARY",
                "description": (
                    "Secretaria que consolida solicitudes "
                    "de materiales"
                ),
            }
        ],
    )

    # Asignación de secretaria a cada usuario.
    op.add_column(
        "user_reporting",
        sa.Column(
            "secretary_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_user_reporting_secretary",
        "user_reporting",
        "users",
        ["secretary_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_index(
        "ix_user_reporting_secretary_id",
        "user_reporting",
        ["secretary_id"],
    )

    # Ampliamos los estados de las solicitudes individuales.
    # Se conservan los estados anteriores para no romper
    # las solicitudes existentes.
    op.drop_constraint(
        "ck_material_request_status",
        "material_requests",
        type_="check",
    )

    op.create_check_constraint(
        "ck_material_request_status",
        "material_requests",
        """
        status IN (
            'PENDING_APPROVAL',
            'PENDING_SECRETARY',
            'IN_CONSOLIDATION',
            'CONSOLIDATED',
            'CORRECTION_REQUESTED',
            'APPROVED',
            'REJECTED',
            'PARTIALLY_DELIVERED',
            'DELIVERED',
            'CANCELLED'
        )
        """,
    )

    # Cabecera de la solicitud consolidada.
    op.create_table(
        "consolidated_requests",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "secretary_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "primary_supervisor_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "alternate_supervisor_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default="DRAFT",
        ),
        sa.Column(
            "purpose",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "approved_by_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "rejection_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "correction_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["secretary_id"],
            ["users.id"],
            name="fk_consolidated_requests_secretary",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["primary_supervisor_id"],
            ["users.id"],
            name="fk_consolidated_requests_primary_supervisor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["alternate_supervisor_id"],
            ["users.id"],
            name="fk_consolidated_requests_alternate_supervisor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_id"],
            ["users.id"],
            name="fk_consolidated_requests_approved_by",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            """
            status IN (
                'DRAFT',
                'PENDING_APPROVAL',
                'APPROVED',
                'REJECTED',
                'CORRECTION_REQUESTED',
                'SENT_TO_WAREHOUSE',
                'COMPLETED',
                'CANCELLED'
            )
            """,
            name="ck_consolidated_request_status",
        ),
    )

    op.create_index(
        "ix_consolidated_requests_secretary_id",
        "consolidated_requests",
        ["secretary_id"],
    )

    op.create_index(
        "ix_consolidated_requests_status",
        "consolidated_requests",
        ["status"],
    )

    # Relaciona cada artículo individual con la consolidación.
    # request_item_id UNIQUE impide incluir el mismo artículo
    # en dos consolidaciones diferentes.
    op.create_table(
        "consolidated_request_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "consolidated_request_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "request_item_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["consolidated_request_id"],
            ["consolidated_requests.id"],
            name="fk_consolidated_items_request",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["request_item_id"],
            ["request_items.id"],
            name="fk_consolidated_items_request_item",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "request_item_id",
            name="uq_consolidated_request_item",
        ),
    )

    op.create_index(
        "ix_consolidated_request_items_consolidated_id",
        "consolidated_request_items",
        ["consolidated_request_id"],
    )

    # Auditoría de cambios y acciones.
    op.create_table(
        "material_request_audit",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "request_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "consolidated_request_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "actor_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "event_type",
            sa.String(length=50),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "before_data",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "after_data",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["material_requests.id"],
            name="fk_request_audit_request",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["consolidated_request_id"],
            ["consolidated_requests.id"],
            name="fk_request_audit_consolidated",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name="fk_request_audit_actor",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            """
            request_id IS NOT NULL
            OR consolidated_request_id IS NOT NULL
            """,
            name="ck_request_audit_has_reference",
        ),
    )

    op.create_index(
        "ix_material_request_audit_request_id",
        "material_request_audit",
        ["request_id"],
    )

    op.create_index(
        "ix_material_request_audit_consolidated_id",
        "material_request_audit",
        ["consolidated_request_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_material_request_audit_consolidated_id",
        table_name="material_request_audit",
    )
    op.drop_index(
        "ix_material_request_audit_request_id",
        table_name="material_request_audit",
    )
    op.drop_table("material_request_audit")

    op.drop_index(
        "ix_consolidated_request_items_consolidated_id",
        table_name="consolidated_request_items",
    )
    op.drop_table("consolidated_request_items")

    op.drop_index(
        "ix_consolidated_requests_status",
        table_name="consolidated_requests",
    )
    op.drop_index(
        "ix_consolidated_requests_secretary_id",
        table_name="consolidated_requests",
    )
    op.drop_table("consolidated_requests")

    op.drop_constraint(
        "ck_material_request_status",
        "material_requests",
        type_="check",
    )

    op.create_check_constraint(
        "ck_material_request_status",
        "material_requests",
        """
        status IN (
            'PENDING_APPROVAL',
            'APPROVED',
            'REJECTED',
            'PARTIALLY_DELIVERED',
            'DELIVERED',
            'CANCELLED'
        )
        """,
    )

    op.drop_index(
        "ix_user_reporting_secretary_id",
        table_name="user_reporting",
    )
    op.drop_constraint(
        "fk_user_reporting_secretary",
        "user_reporting",
        type_="foreignkey",
    )
    op.drop_column("user_reporting", "secretary_id")

    op.execute(
        "DELETE FROM roles WHERE name = 'SECRETARY'"
    )