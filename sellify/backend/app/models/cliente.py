from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Cliente(Base):
    __tablename__ = "clientes"
    __table_args__ = (UniqueConstraint("negocio_id", "telefono"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    negocio_id: Mapped[int] = mapped_column(ForeignKey("negocios.id"))
    telefono: Mapped[str] = mapped_column(Text)  # E.164: +52XXXXXXXXXX
    nombre: Mapped[str] = mapped_column(Text)
    pin_hash: Mapped[str] = mapped_column(Text)
    pin_intentos: Mapped[int] = mapped_column(Integer, server_default="0")
    pin_bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # El PIN se lo dio el negocio (reinicio en caja, dictado en voz alta): al entrar debe crear uno propio.
    pin_temporal: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    privacidad_aceptada_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
