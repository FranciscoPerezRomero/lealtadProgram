from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import engine
from app.routers import admin, auth, panel, publico, sse
from app.services.notificaciones import notificador


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    notificador.iniciar(get_settings().database_url.replace("postgresql+asyncpg://", "postgresql://", 1))
    yield
    await notificador.detener()
    await engine.dispose()


app = FastAPI(title="Sellify API", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.include_router(publico.router)
app.include_router(sse.router)
app.include_router(auth.router)
app.include_router(panel.router)
app.include_router(admin.router)


@app.exception_handler(RequestValidationError)
async def _validacion(_req: Request, exc: RequestValidationError) -> JSONResponse:
    """Errores de validación con el mismo formato {"detail": {"codigo": ...}} que el resto."""
    campos = sorted({str(e["loc"][-1]) for e in exc.errors() if e.get("loc")})
    codigo = "telefono_invalido" if "telefono" in campos else "datos_invalidos"
    return JSONResponse({"detail": {"codigo": codigo, "campos": campos}}, status_code=422)


@app.get("/api/salud")
async def salud() -> dict[str, object]:
    """Verifica que la API y la base respondan. Solo accesible desde el propio VPS (Nginx)."""
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {
        "estado": "ok",
        "listen": notificador.conectado.is_set(),
        "sse_abiertas": notificador.conexiones_abiertas,
    }
