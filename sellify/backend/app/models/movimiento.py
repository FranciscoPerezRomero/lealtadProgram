from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Movimiento(Base):
    __tablename__ = "movimientos"
    __table_args__ = (
        CheckConstraint("tipo IN ('sello','canje','reset_pin','ajuste')", name="tipo_valido"),
        Index("ix_movimientos_negocio_fecha", "negocio_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tarjeta_id: Mapped[int] = mapped_column(ForeignKey("tarjetas.id", ondelete="CASCADE"))
    negocio_id: Mapped[int] = mapped_column(ForeignKey("negocios.id"))
    tipo: Mapped[str] = mapped_column(Text)
    cantidad: Mapped[int] = mapped_column(Integer)
    premio: Mapped[str | None] = mapped_column(Text)  # en canjes: qué se entregó
    tendero_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios_tendero.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
