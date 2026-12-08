"""pin temporal

Marca al cliente cuyo PIN se lo dio el negocio (reinicio en caja): al entrar debe crear uno nuevo.

Revision ID: d4e1b7c9a062
Revises: c7a2f5e81d3b
Create Date: 2026-12-08 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d4e1b7c9a062"
down_revision: str | Sequence[str] | None = "c7a2f5e81d3b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("clientes", sa.Column("pin_temporal", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column("clientes", "pin_temporal")
