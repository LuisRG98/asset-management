from alembic import op
import sqlalchemy as sa

revision = "fbe68e830c1a"
down_revision = "3f98c615a425"
branch_labels = None
depends_on = None


def upgrade() -> None:
    roles_table = sa.table(
        "roles",
        sa.column("name", sa.String(length=30)),
        sa.column("description", sa.String(length=150)),
    )

    op.bulk_insert(
        roles_table,
        [
            {"name": "ADMIN", "description": "Administrador del sistema"},
            {"name": "EMPLOYEE", "description": "Empleado que solicita materiales"},
            {"name": "SUPERVISOR", "description": "Supervisor que aprueba solicitudes"},
            {"name": "WAREHOUSE", "description": "Responsable de almacén"},
        ],
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM roles WHERE name IN "
        "('ADMIN', 'EMPLOYEE', 'SUPERVISOR', 'WAREHOUSE')"
    )