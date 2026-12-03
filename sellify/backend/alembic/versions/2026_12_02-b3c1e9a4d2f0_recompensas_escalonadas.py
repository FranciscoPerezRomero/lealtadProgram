"""recompensas escalonadas

Premios intermedios por negocio, premios intermedios ya canjeados por tarjeta
y el premio entregado en cada canje del historial.

Revision ID: b3c1e9a4d2f0
Revises: 72d7b042fb32
Create Date: 2026-12-02 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "b3c1e9a4d2f0"
down_revision: str | Sequence[str] | None = "72d7b042fb32"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "negocios",
        sa.Column(
            "premios_intermedios",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "premios_intermedios_lista", "negocios", "jsonb_typeof(premios_intermedios) = 'array'"
    )
    op.add_column(
        "tarjetas",
        sa.Column("hitos_canjeados", postgresql.ARRAY(sa.Integer()), server_default=sa.text("'{}'"), nullable=False),
    )
    op.add_column("movimientos", sa.Column("premio", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("movimientos", "premio")
    op.drop_column("tarjetas", "hitos_canjeados")
    op.drop_constraint("premios_intermedios_lista", "negocios", type_="check")
    op.drop_column("negocios", "premios_intermedios")
