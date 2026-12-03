from datetime import datetime

from sqlalchemy import ARRAY, CheckConstraint, DateTime, ForeignKey, Integer, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Tarjeta(Base):
    __tablename__ = "tarjetas"
    __table_args__ = (CheckConstraint("sellos >= 0", name="sellos_no_negativos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id", ondelete="CASCADE"), unique=True)
    negocio_id: Mapped[int] = mapped_column(ForeignKey("negocios.id"))
    token: Mapped[str] = mapped_column(Text, unique=True)  # secrets.token_urlsafe(24)
    sellos: Mapped[int] = mapped_column(Integer, server_default="0")
    canjes_total: Mapped[int] = mapped_column(Integer, server_default="0")
    # Premios intermedios (por su número de sellos) ya entregados en la vuelta actual.
    # Se vacía al canjear la meta.
    hitos_canjeados: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default=text("'{}'"))
    ultimo_sello_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
