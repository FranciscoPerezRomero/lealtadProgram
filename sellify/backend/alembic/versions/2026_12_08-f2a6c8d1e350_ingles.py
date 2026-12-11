"""ingles

Tarjeta en español e inglés (Pro): el negocio la activa con `ingles` y puede dar el premio de la
meta en inglés (`premio_en`). Los premios intermedios guardan su `premio_en` dentro de
`premios_intermedios`, y la bienvenida en inglés va en `tema.texto_bienvenida_en`.

Revision ID: f2a6c8d1e350
Revises: e9b3a1f04c27
Create Date: 2026-12-08 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f2a6c8d1e350"
down_revision: str | Sequence[str] | None = "e9b3a1f04c27"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("negocios", sa.Column("ingles", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.add_column("negocios", sa.Column("premio_en", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("negocios", "premio_en")
    op.drop_column("negocios", "ingles")
