"""Dar sello y canjear: UPDATE atómicos + historial + NOTIFY en la misma transacción.

Las condiciones van dentro del WHERE del UPDATE, así dos taps simultáneos
no pueden dar dos sellos: el segundo espera el lock de la fila, vuelve a
evaluar el WHERE con el valor nuevo y no actualiza nada.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errores import error
from app.models import Movimiento, Negocio
from app.services import tarjetas
from app.services.tarjetas import TarjetaCompleta

CANAL = "sellify_tarjeta"

_SQL_SELLO = text("""
    UPDATE tarjetas t
       SET sellos = t.sellos + 1, ultimo_sello_at = now()
      FROM negocios n
     WHERE t.token = :token AND t.negocio_id = :negocio_id AND n.id = t.negocio_id
       AND (t.ultimo_sello_at IS NULL
            OR t.ultimo_sello_at <= now() - make_interval(hours => n.horas_entre_sellos))
 RETURNING t.id
""")

_SQL_CANJE = text("""
    UPDATE tarjetas t
       SET sellos = t.sellos - n.meta_sellos, canjes_total = t.canjes_total + 1
      FROM negocios n
     WHERE t.token = :token AND t.negocio_id = :negocio_id AND n.id = t.negocio_id
       AND t.sellos >= n.meta_sellos
 RETURNING t.id
""")


async def notificar(session: AsyncSession, tarjeta_id: int) -> None:
    """Postgres entrega el aviso al hacer COMMIT (y lo descarta si hay ROLLBACK)."""
    await session.execute(text("SELECT pg_notify(:canal, :payload)"), {"canal": CANAL, "payload": str(tarjeta_id)})


async def dar_sello(session: AsyncSession, negocio: Negocio, token: str, tendero_id: int) -> TarjetaCompleta:
    tarjeta_id = await session.scalar(_SQL_SELLO, {"token": token, "negocio_id": negocio.id})
    if tarjeta_id is None:
        tc = await tarjetas.por_token(session, negocio.id, token)
        if tc is None:
            error(404, "tarjeta_no_encontrada")
        proximo = tarjetas.proximo_sello(tc.tarjeta, negocio)
        error(409, "muy_pronto", proximo_sello_at=proximo.isoformat() if proximo else None)
    session.add(Movimiento(tarjeta_id=tarjeta_id, negocio_id=negocio.id, tipo="sello", cantidad=1, tendero_id=tendero_id))
    await notificar(session, tarjeta_id)
    await session.commit()
    return await _recargar(session, negocio, token)


async def canjear(session: AsyncSession, negocio: Negocio, token: str, tendero_id: int) -> TarjetaCompleta:
    tarjeta_id = await session.scalar(_SQL_CANJE, {"token": token, "negocio_id": negocio.id})
    if tarjeta_id is None:
        tc = await tarjetas.por_token(session, negocio.id, token)
        if tc is None:
            error(404, "tarjeta_no_encontrada")
        error(409, "sellos_insuficientes", sellos=tc.tarjeta.sellos, meta_sellos=negocio.meta_sellos)
    session.add(
        Movimiento(
            tarjeta_id=tarjeta_id, negocio_id=negocio.id, tipo="canje", cantidad=-negocio.meta_sellos, tendero_id=tendero_id
        )
    )
    await notificar(session, tarjeta_id)
    await session.commit()
    return await _recargar(session, negocio, token)


async def _recargar(session: AsyncSession, negocio: Negocio, token: str) -> TarjetaCompleta:
    # Relee solo la tarjeta: el UPDATE fue SQL directo y la sesión no lo vio.
    tc = await tarjetas.por_token(session, negocio.id, token, releer=True)
    assert tc is not None
    return tc
