"""sesiones desde

Fecha desde la que valen las sesiones de un usuario del panel: cambiar o reiniciar su contraseña
(o desactivarlo) cierra las sesiones abiertas antes.

Revision ID: e9b3a1f04c27
Revises: d4e1b7c9a062
Create Date: 2026-12-08 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e9b3a1f04c27"
down_revision: str | Sequence[str] | None = "d4e1b7c9a062"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("usuarios_tendero", sa.Column("sesiones_desde", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("usuarios_tendero", "sesiones_desde")
