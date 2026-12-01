"""Escucha LISTEN sellify_tarjeta y despierta solo a las tarjetas afectadas.

Una sola conexión a Postgres por worker, sin importar cuántas tarjetas
haya abiertas. Si la conexión se cae, se reconecta y avisa a todas las
tarjetas abiertas para que relean su estado (por si se perdió un aviso).
"""

import asyncio
import logging
from collections import defaultdict

import asyncpg

from app.services.sellos import CANAL

log = logging.getLogger("sellify.notificaciones")


class Notificador:
    def __init__(self) -> None:
        self._suscriptores: dict[int, set[asyncio.Queue[None]]] = defaultdict(set)
        self._tarea: asyncio.Task[None] | None = None
        self.conectado = asyncio.Event()

    # --- Suscripciones (las usa el endpoint SSE) ---------------------------
    def suscribir(self, tarjeta_id: int) -> asyncio.Queue[None]:
        # maxsize=1: varios avisos seguidos se juntan en una sola relectura.
        cola: asyncio.Queue[None] = asyncio.Queue(maxsize=1)
        self._suscriptores[tarjeta_id].add(cola)
        return cola

    def desuscribir(self, tarjeta_id: int, cola: asyncio.Queue[None]) -> None:
        colas = self._suscriptores.get(tarjeta_id)
        if colas is not None:
            colas.discard(cola)
            if not colas:
                del self._suscriptores[tarjeta_id]

    @property
    def conexiones_abiertas(self) -> int:
        return sum(len(c) for c in self._suscriptores.values())

    def _despertar(self, colas: set[asyncio.Queue[None]]) -> None:
        for cola in list(colas):
            try:
                cola.put_nowait(None)
            except asyncio.QueueFull:
                pass

    def _al_notificar(self, _conn: object, _pid: int, _canal: str, payload: str) -> None:
        try:
            tarjeta_id = int(payload)
        except ValueError:
            return
        self._despertar(self._suscriptores.get(tarjeta_id, set()))

    # --- Ciclo de vida -----------------------------------------------------
    def iniciar(self, dsn: str) -> None:
        self._tarea = asyncio.create_task(self._bucle(dsn), name="sellify-listen")

    async def detener(self) -> None:
        if self._tarea:
            self._tarea.cancel()
            try:
                await self._tarea
            except asyncio.CancelledError:
                pass

    async def _bucle(self, dsn: str) -> None:
        while True:
            conn: asyncpg.Connection | None = None
            try:
                conn = await asyncpg.connect(dsn)
                perdida = asyncio.Event()
                conn.add_termination_listener(lambda _c: perdida.set())
                await conn.add_listener(CANAL, self._al_notificar)
                self.conectado.set()
                for colas in list(self._suscriptores.values()):
                    self._despertar(colas)
                while not perdida.is_set():
                    try:
                        await asyncio.wait_for(perdida.wait(), timeout=60)
                    except TimeoutError:
                        # Detecta conexiones muertas que el socket no reporta.
                        await conn.fetchval("SELECT 1", timeout=5)
            except asyncio.CancelledError:
                if conn is not None:
                    await conn.close(timeout=2)
                raise
            except Exception:
                log.exception("LISTEN perdido; reintentando en 2 s")
            finally:
                self.conectado.clear()
            if conn is not None and not conn.is_closed():
                conn.terminate()
            await asyncio.sleep(2)


notificador = Notificador()
