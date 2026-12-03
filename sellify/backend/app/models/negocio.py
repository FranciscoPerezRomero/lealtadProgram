from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

SLUG_REGEX = r"^[a-z0-9]([a-z0-9-]{0,40}[a-z0-9])?$"


class Negocio(Base):
    __tablename__ = "negocios"
    __table_args__ = (
        CheckConstraint(f"slug ~ '{SLUG_REGEX}'", name="slug_valido"),
        CheckConstraint("plan IN ('basico','pro','premium')", name="plan_valido"),
        CheckConstraint("meta_sellos BETWEEN 1 AND 50", name="meta_sellos_rango"),
        CheckConstraint("horas_entre_sellos BETWEEN 0 AND 168", name="horas_entre_sellos_rango"),
        CheckConstraint("jsonb_typeof(premios_intermedios) = 'array'", name="premios_intermedios_lista"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    nombre: Mapped[str] = mapped_column(Text)
    plan: Mapped[str] = mapped_column(Text, server_default="basico")
    activo: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    pagado_hasta: Mapped[date | None] = mapped_column(Date)
    meta_sellos: Mapped[int] = mapped_column(Integer, server_default="10")
    premio: Mapped[str] = mapped_column(Text)  # premio de la meta (la última recompensa)
    # Premios antes de la meta: [{"sellos": 2, "premio": "1 sticker"}], ordenados y < meta_sellos.
    # Se validan en app/services/recompensas.py.
    premios_intermedios: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    horas_entre_sellos: Mapped[int] = mapped_column(Integer, server_default="4")
    tema: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    datos_legales: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    es_demo: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
