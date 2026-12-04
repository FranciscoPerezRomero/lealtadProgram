from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída de variables de entorno (prefijo SELLIFY_) o de backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="SELLIFY_", extra="ignore")

    # postgresql+asyncpg://sellify:<password>@127.0.0.1:5432/sellify
    database_url: str
    # Pool chico a propósito: el rol de Postgres tiene CONNECTION LIMIT 10.
    # 1 worker × (pool 3 + overflow 2) + 1 conexión LISTEN = 6,
    # y quedan 4 libres para alembic, el CLI y pg_dump con el servicio encendido.
    # Las conexiones se prestan por milisegundos: 5 atienden cientos de consultas/s.
    db_pool_size: int = 3
    db_max_overflow: int = 2
    # Si todas están ocupadas, la petición espera en fila hasta este tiempo (s).
    db_pool_timeout: int = 10

    jwt_secret: str
    jwt_horas: int = 12

    # Dominio base: <slug>.sellos.plicdreft.com
    dominio_base: str = "sellos.plicdreft.com"
    zona_horaria: str = "America/Mexico_City"

    # API de administración (/api/admin/v1) que usa Hatchway desde el propio VPS.
    # Sin token configurado, la API de admin responde 503 (deshabilitada).
    admin_token: str | None = None
    # Cola de certificados HTTPS: la API deja pedidos en pendientes/, un servicio
    # root (sellify-certificados.path) corre certbot y escribe el resultado en estado/.
    dir_certificados: str = "/srv/sellify/certificados"
    # Logos de los negocios (los sirve Nginx en /logos/). Ver app/services/logos.py.
    dir_logos: str = "/srv/sellify/logos"

    # Cookies con flag Secure; desactivar solo en desarrollo local sin HTTPS.
    cookies_seguras: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
