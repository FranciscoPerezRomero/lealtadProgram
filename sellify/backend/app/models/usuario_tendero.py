from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class UsuarioTendero(Base):
    __tablename__ = "usuarios_tendero"
    __table_args__ = (
        UniqueConstraint("negocio_id", "email"),
        CheckConstraint("rol IN ('dueno','cajero')", name="rol_valido"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    negocio_id: Mapped[int] = mapped_column(ForeignKey("negocios.id"))
    email: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    rol: Mapped[str] = mapped_column(Text)
    activo: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    # Contraseña inicial generada por el CLI: se obliga a cambiarla al primer login.
    debe_cambiar_password: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    # Las sesiones (JWT) emitidas antes de esta fecha ya no valen: se fija al cambiar o reiniciar la contraseña.
    sesiones_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
