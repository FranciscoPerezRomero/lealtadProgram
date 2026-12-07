"""Dar sello y canjear: UPDATE atómicos + historial + NOTIFY en la misma transacción.

Las condiciones van dentro del WHERE del UPDATE, así dos taps simultáneos
no pueden dar dos sellos: el segundo espera el lock de la fila, vuelve a
evaluar el WHERE con el valor nuevo y no actualiza nada.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errores import error
from app.models import Movimiento, Negocio
from app.services import planes, recompensas, tarjetas
from app.services.tarjetas import TarjetaCompleta

CANAL = "sellify_tarjeta"

_SQL_SELLO = text("""
    UPDATE tarjetas t
       SET sellos = t.sellos + :cantidad, ultimo_sello_at = now()
      FROM negocios n
     WHERE t.token = :token AND t.negocio_id = :negocio_id AND n.id = t.negocio_id
       AND (t.ultimo_sello_at IS NULL
            OR t.ultimo_sello_at <= now() - make_interval(hours => n.horas_entre_sellos))
 RETURNING t.id
""")

# Meta: descuenta los sellos y empieza otra vuelta (los premios intermedios vuelven a estar disponibles).
_SQL_CANJE_META = text("""
    UPDATE tarjetas t
       SET sellos = t.sellos - n.meta_sellos, canjes_total = t.canjes_total + 1, hitos_canjeados = '{}'
      FROM negocios n
     WHERE t.token = :token AND t.negocio_id = :negocio_id AND n.id = t.negocio_id
       AND t.sellos >= n.meta_sellos
 RETURNING t.id
""")

# Premio intermedio: no descuenta sellos; una vez por vuelta.
_SQL_CANJE_INTERMEDIO = text("""
    UPDATE tarjetas t
       SET hitos_canjeados = array_append(t.hitos_canjeados, :hito), canjes_total = t.canjes_total + 1
     WHERE t.token = :token AND t.negocio_id = :negocio_id
       AND t.sellos >= :hito AND NOT (:hito = ANY(t.hitos_canjeados))
 RETURNING t.id
""")


async def notificar(session: AsyncSession, tarjeta_id: int) -> None:
    """Postgres entrega el aviso al hacer COMMIT (y lo descarta si hay ROLLBACK)."""
    await session.execute(text("SELECT pg_notify(:canal, :payload)"), {"canal": CANAL, "payload": str(tarjeta_id)})


async def dar_sello(
    session: AsyncSession, negocio: Negocio, token: str, tendero_id: int
) -> tuple[TarjetaCompleta, int]:
    """Una visita = un movimiento. En día de doble sello (Pro) suma 2. Devuelve (tarjeta, sellos sumados)."""
    cantidad = planes.sellos_por_visita(negocio)
    tarjeta_id = await session.scalar(_SQL_SELLO, {"token": token, "negocio_id": negocio.id, "cantidad": cantidad})
    if tarjeta_id is None:
        tc = await tarjetas.por_token(session, negocio.id, token)
        if tc is None:
            error(404, "tarjeta_no_encontrada")
        proximo = tarjetas.proximo_sello(tc.tarjeta, negocio)
        error(409, "muy_pronto", proximo_sello_at=proximo.isoformat() if proximo else None)
    session.add(Movimiento(tarjeta_id=tarjeta_id, negocio_id=negocio.id, tipo="sello", cantidad=cantidad, tendero_id=tendero_id))
    await notificar(session, tarjeta_id)
    await session.commit()
    return await _recargar(session, negocio, token), cantidad


async def canjear(
    session: AsyncSession, negocio: Negocio, token: str, tendero_id: int, hito: int | None = None
) -> TarjetaCompleta:
    """`hito` = sellos de la recompensa a canjear; None o meta_sellos = la meta."""
    es_meta = hito is None or hito == negocio.meta_sellos
    if es_meta:
        hito, premio = negocio.meta_sellos, negocio.premio
        tarjeta_id = await session.scalar(_SQL_CANJE_META, {"token": token, "negocio_id": negocio.id})
    else:
        r = recompensas.intermedio(negocio, hito)
        if r is None:
            error(422, "recompensa_invalida")
        premio = r["premio"]
        tarjeta_id = await session.scalar(
            _SQL_CANJE_INTERMEDIO, {"token": token, "negocio_id": negocio.id, "hito": hito}
        )
    if tarjeta_id is None:
        tc = await tarjetas.por_token(session, negocio.id, token)
        if tc is None:
            error(404, "tarjeta_no_encontrada")
        if not es_meta and hito in (tc.tarjeta.hitos_canjeados or []):
            error(409, "premio_ya_canjeado", premio=premio)
        error(409, "sellos_insuficientes", sellos=tc.tarjeta.sellos, meta_sellos=hito, premio=premio)
    session.add(
        Movimiento(
            tarjeta_id=tarjeta_id,
            negocio_id=negocio.id,
            tipo="canje",
            cantidad=-hito if es_meta else 0,
            premio=premio,
            tendero_id=tendero_id,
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
