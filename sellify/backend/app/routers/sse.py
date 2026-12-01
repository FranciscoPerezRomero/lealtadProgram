"""Server-Sent Events: la tarjeta del cliente se actualiza en vivo.

Mientras espera, el endpoint NO retiene ninguna conexión a la base: solo
abre una sesión corta para leer el estado cuando llega un aviso.
"""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.core import cookies
from app.core.database import SessionLocal
from app.core.errores import error
from app.models import Negocio
from app.services import tarjetas
from app.services.notificaciones import notificador
from app.services.tenant import slug_desde_host

router = APIRouter(prefix="/api", tags=["sse"])

LATIDO_S = 25          # comentario ": ping" para que proxies no corten la conexión
DURACION_MAX_S = 300   # el servidor cierra a los 5 min; el navegador reconecta si sigue visible


async def _leer(slug: str, token: str | None) -> tuple[int, dict[str, Any]] | None:
    async with SessionLocal() as session:
        negocio = await session.scalar(select(Negocio).where(Negocio.slug == slug))
        if negocio is None:
            return None
        tc = await tarjetas.por_token(session, negocio.id, token)
        if tc is None:
            return None
        return tc.tarjeta.id, tarjetas.vista_cliente(tc, negocio)


def _evento(datos: dict[str, Any]) -> str:
    return f"event: tarjeta\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n"


@router.get("/sse")
async def sse(request: Request) -> StreamingResponse:
    # Sin dependencias de sesión a propósito: Depends(get_session) mantendría
    # la conexión del pool abierta durante todo el stream.
    slug = slug_desde_host(request.headers.get("host"))
    token = request.cookies.get(cookies.nombre_tarjeta())
    inicial = await _leer(slug, token) if slug else None
    if inicial is None:
        error(401, "sin_sesion")
    tarjeta_id, estado = inicial

    async def eventos() -> AsyncIterator[str]:
        cola = notificador.suscribir(tarjeta_id)
        loop = asyncio.get_running_loop()
        fin = loop.time() + DURACION_MAX_S
        try:
            yield "retry: 3000\n\n"
            yield _evento(estado)
            while (restante := fin - loop.time()) > 0:
                try:
                    await asyncio.wait_for(cola.get(), timeout=min(LATIDO_S, restante))
                except TimeoutError:
                    yield ": ping\n\n"
                    continue
                nuevo = await _leer(slug, token)
                if nuevo is None:  # token regenerado o cliente eliminado
                    yield "event: fin\ndata: {}\n\n"
                    return
                yield _evento(nuevo[1])
        finally:
            notificador.desuscribir(tarjeta_id, cola)

    return StreamingResponse(
        eventos(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
