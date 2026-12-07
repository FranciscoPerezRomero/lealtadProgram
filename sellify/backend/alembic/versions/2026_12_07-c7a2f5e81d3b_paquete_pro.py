"""paquete pro

Días de doble sello por negocio y fin del plan "premium" (solo quedan básico y pro).

Revision ID: c7a2f5e81d3b
Revises: b3c1e9a4d2f0
Create Date: 2026-12-07 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c7a2f5e81d3b"
down_revision: str | Sequence[str] | None = "b3c1e9a4d2f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "negocios",
        sa.Column("doble_sello_dias", postgresql.ARRAY(sa.Integer()), server_default=sa.text("'{}'"), nullable=False),
    )
    op.create_check_constraint(
        "doble_sello_dias_validos", "negocios", "doble_sello_dias <@ ARRAY[1,2,3,4,5,6,7]"
    )
    # Premium ya no existe: quien lo tuviera conserva todo como Pro.
    op.execute("UPDATE negocios SET plan = 'pro' WHERE plan = 'premium'")
    op.drop_constraint("plan_valido", "negocios", type_="check")
    op.create_check_constraint("plan_valido", "negocios", "plan IN ('basico','pro')")


def downgrade() -> None:
    op.drop_constraint("plan_valido", "negocios", type_="check")
    op.create_check_constraint("plan_valido", "negocios", "plan IN ('basico','pro','premium')")
    op.drop_constraint("doble_sello_dias_validos", "negocios", type_="check")
    op.drop_column("negocios", "doble_sello_dias")
