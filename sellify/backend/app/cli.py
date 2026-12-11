"""Administración de Sellify desde la terminal (super admin del MVP).

Uso:  uv run python -m app.cli <comando> [opciones]      (en el VPS: .venv/bin/python -m app.cli ...)
Ayuda: uv run python -m app.cli -h
"""

import argparse
import asyncio
import getpass
import re
import secrets
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.core.security import hashear
from app.models import Cliente, Negocio, UsuarioTendero
from app.models.negocio import SLUG_REGEX
from app.services import cartel, logos, recompensas, usuarios

DIAS_GRACIA = 7
DEMO_CAJERO = ("cajero@demo.mx", "demo1234")  # se publican en la landing
WEBROOT = "/var/www/letsencrypt"


def _url(slug: str) -> str:
    return f"https://{slug}.{get_settings().dominio_base}"


def _hoy_mx() -> date:
    return datetime.now(ZoneInfo(get_settings().zona_horaria)).date()


def _password() -> str:
    return secrets.token_urlsafe(9)


async def _negocio(s, slug: str) -> Negocio:  # type: ignore[no-untyped-def]
    n = await s.scalar(select(Negocio).where(Negocio.slug == slug))
    if n is None:
        sys.exit(f"✗ No existe el negocio '{slug}'")
    return n


def _certbot(slug: str, ejecutar: bool) -> None:
    host = f"{slug}.{get_settings().dominio_base}"
    cmd = ["sudo", "certbot", "certonly", "--webroot", "-w", WEBROOT, "-d", host, "--non-interactive"]
    if not ejecutar:
        print(f"\n→ Certificado HTTPS (ejecutar en el VPS):\n  {' '.join(cmd)}")
        return
    print(f"→ Emitiendo certificado para {host} ...")
    r = subprocess.run(cmd, check=False)
    if r.returncode != 0:
        sys.exit("✗ certbot falló: revisa que el DNS *.sellos apunte al VPS y que sellify-http.conf esté activo")
    print("✓ Certificado emitido")


# --- Comandos ----------------------------------------------------------------


async def crear_negocio(a: argparse.Namespace) -> None:
    if not re.match(SLUG_REGEX, a.slug):
        sys.exit("✗ Slug inválido: minúsculas, números y guiones (ej. cafeteria-lupita)")
    tema = {
        k: v
        for k, v in {
            "color_primario": a.color_primario,
            "color_secundario": a.color_secundario,
            "color_texto": a.color_texto,
            "icono_sello": a.icono,
            "texto_bienvenida": a.bienvenida,
        }.items()
        if v
    }
    try:
        lista = recompensas.validar([*a.intermedio, {"sellos": a.meta, "premio": a.premio}])
    except ValueError as e:
        sys.exit(f"✗ Recompensas inválidas: {e}")
    legales = {k: v for k, v in {"responsable": a.responsable, "domicilio": a.domicilio, "contacto": a.contacto}.items() if v}
    pass_dueno = _password()
    async with SessionLocal() as s:
        n = Negocio(
            slug=a.slug,
            nombre=a.nombre,
            horas_entre_sellos=0 if a.demo else a.horas,
            plan=a.plan,
            tema=tema,
            datos_legales=legales,
            pagado_hasta=a.pagado_hasta,
            es_demo=a.demo,
        )
        recompensas.aplicar(n, lista)
        s.add(n)
        try:
            await s.flush()
        except IntegrityError:
            sys.exit(f"✗ Ya existe un negocio con slug '{a.slug}'")
        s.add(
            UsuarioTendero(negocio_id=n.id, email=a.email_dueno.lower(), password_hash=await hashear(pass_dueno), rol="dueno")
        )
        if a.demo:
            s.add(
                UsuarioTendero(
                    negocio_id=n.id,
                    email=DEMO_CAJERO[0],
                    password_hash=await hashear(DEMO_CAJERO[1]),
                    rol="cajero",
                    debe_cambiar_password=False,
                )
            )
        await s.commit()
        png, pdf = cartel.generar(n, _url(n.slug), Path(a.carteles))

    print(f"✓ Negocio creado: {n.nombre}  →  {_url(n.slug)}")
    print(f"  Panel:  {_url(n.slug)}/panel")
    print(f"  Dueño:  {a.email_dueno.lower()}  /  contraseña inicial: {pass_dueno}   (se le pedirá cambiarla)")
    if a.demo:
        print(f"  Cajero demo (público): {DEMO_CAJERO[0]} / {DEMO_CAJERO[1]}")
    print(f"  Cartel: {png}  y  {pdf}")
    _certbot(n.slug, a.certbot)


async def crear_usuario(a: argparse.Namespace) -> None:
    password = _password()
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
        s.add(UsuarioTendero(negocio_id=n.id, email=a.email.lower(), password_hash=await hashear(password), rol=a.rol))
        try:
            await s.commit()
        except IntegrityError:
            sys.exit(f"✗ Ya existe {a.email} en {a.slug}")
    print(f"✓ {a.rol} creado en {a.slug}: {a.email.lower()}  /  contraseña inicial: {password}")


async def reset_password(a: argparse.Namespace) -> None:
    password = _password()
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
        u = await _usuario(s, n, a.email)
        await usuarios.fijar_password(u, password, temporal=True)
        u.activo = True
        await s.commit()
    print(f"✓ Nueva contraseña temporal para {u.email}: {password}  (sus sesiones abiertas se cerraron)")


async def _usuario(s, n: Negocio, email: str) -> UsuarioTendero:  # type: ignore[no-untyped-def]
    u = await s.scalar(
        select(UsuarioTendero).where(UsuarioTendero.negocio_id == n.id, UsuarioTendero.email == email.lower())
    )
    if u is None:
        sys.exit(f"✗ No existe {email} en {n.slug}  (ver: usuarios --slug {n.slug})")
    return u


async def listar_usuarios(a: argparse.Namespace) -> None:
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
        filas = (
            await s.scalars(
                select(UsuarioTendero)
                .where(UsuarioTendero.negocio_id == n.id)
                .order_by(UsuarioTendero.rol.desc(), UsuarioTendero.created_at)
            )
        ).all()
    print(f"{'EMAIL':<36}{'ROL':<8}{'ESTADO':<10}{'CONTRASEÑA':<22}CREADO")
    for u in filas:
        clave = "temporal (cambiarla)" if u.debe_cambiar_password else "propia"
        creado = u.created_at.astimezone(ZoneInfo(get_settings().zona_horaria)).strftime("%Y-%m-%d %H:%M")
        print(f"{u.email:<36}{u.rol:<8}{'activo' if u.activo else 'INACTIVO':<10}{clave:<22}{creado}")


def _pedir_password() -> str:
    """Se escribe sin que se vea y no queda en el historial de la terminal."""
    p1 = getpass.getpass(f"Nueva contraseña (mínimo {usuarios.PASSWORD_MIN} caracteres): ")
    if len(p1) < usuarios.PASSWORD_MIN:
        sys.exit(f"✗ Debe tener al menos {usuarios.PASSWORD_MIN} caracteres")
    if getpass.getpass("Repítela: ") != p1:
        sys.exit("✗ No coinciden")
    return p1


async def fijar_password(a: argparse.Namespace) -> None:
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
        if a.todos:
            q = select(UsuarioTendero).where(UsuarioTendero.negocio_id == n.id, UsuarioTendero.activo)
            if a.rol:
                q = q.where(UsuarioTendero.rol == a.rol)
            elegidos = list((await s.scalars(q)).all())
        else:
            elegidos = [await _usuario(s, n, a.email)]
        if not elegidos:
            sys.exit("✗ No hay usuarios activos que coincidan")
        print("Se cambiará la contraseña de:", ", ".join(f"{u.email} ({u.rol})" for u in elegidos))
        password = _pedir_password()
        for u in elegidos:
            await usuarios.fijar_password(u, password, temporal=a.temporal)
            u.activo = True
        await s.commit()
    extra = "; al entrar se les pedirá cambiarla" if a.temporal else ""
    print(f"✓ Contraseña cambiada a {len(elegidos)} usuario(s){extra}. Sus sesiones abiertas se cerraron.")


async def usuario_activo(a: argparse.Namespace, activo: bool) -> None:
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
        u = await _usuario(s, n, a.email)
        u.activo = activo
        usuarios.cerrar_sesiones(u)
        await s.commit()
    print(f"✓ {u.email}: {'activado' if activo else 'desactivado (ya no puede entrar al panel)'}")


async def marcar_pago(a: argparse.Namespace) -> None:
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
        n.pagado_hasta = a.hasta
        n.activo = True
        await s.commit()
    print(f"✓ {a.slug}: pagado hasta {a.hasta} (activo)")


async def cambiar_activo(a: argparse.Namespace, activo: bool) -> None:
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
        n.activo = activo
        await s.commit()
    print(f"✓ {a.slug}: {'activado' if activo else 'desactivado (los sellos de sus clientes se conservan)'}")


async def listar(_a: argparse.Namespace) -> None:
    hoy = _hoy_mx()
    async with SessionLocal() as s:
        filas = (
            await s.execute(
                text("""
                    SELECT n.slug, n.nombre, n.plan, n.activo, n.pagado_hasta, n.es_demo,
                           (SELECT count(*) FROM clientes c WHERE c.negocio_id = n.id) AS clientes
                      FROM negocios n ORDER BY n.created_at
                """)
            )
        ).all()
    if not filas:
        print("(sin negocios)")
        return
    print(f"{'SLUG':<24}{'PLAN':<9}{'ESTADO':<10}{'PAGADO HASTA':<15}{'CLIENTES':>8}  NOMBRE")
    for f in filas:
        if f.es_demo:
            pago = "demo"
        elif f.pagado_hasta is None:
            pago = "—"
        else:
            dias = (f.pagado_hasta - hoy).days
            pago = f"{f.pagado_hasta}" + (" ⚠" if dias <= 5 else "")
        print(f"{f.slug:<24}{f.plan:<9}{'activo' if f.activo else 'INACTIVO':<10}{pago:<15}{f.clientes:>8}  {f.nombre}")


async def colores_logo(_a: argparse.Namespace) -> None:
    """Calcula `tema.colores_logo` de los logos subidos antes de que existiera (se corre una vez)."""
    async with SessionLocal() as s:
        for n in (await s.scalars(select(Negocio).order_by(Negocio.id))).all():
            tema = n.tema or {}
            if not tema.get("logo_url") or "colores_logo" in tema:
                continue
            try:
                c = logos.colores_del_archivo(n.slug, tema["logo_url"])
            except OSError as e:
                print(f"✗ {n.slug}: no se pudo leer el logo ({e})")
                continue
            n.tema = {**tema, "colores_logo": c}
            print(f"✓ {n.slug}: {' '.join(c) or '(sin colores)'}")
        await s.commit()


async def cartel_cmd(a: argparse.Namespace) -> None:
    async with SessionLocal() as s:
        n = await _negocio(s, a.slug)
    png, pdf = cartel.generar(n, _url(n.slug), Path(a.carteles))
    print(f"✓ Cartel: {png}  y  {pdf}")


async def reset_demo(_a: argparse.Namespace | None = None) -> int:
    async with SessionLocal() as s:
        ids = select(Negocio.id).where(Negocio.es_demo)
        r = await s.execute(delete(Cliente).where(Cliente.negocio_id.in_(ids)))
        await s.commit()
    print(f"✓ Demo reiniciada: {r.rowcount} clientes borrados")
    return r.rowcount


async def tareas_diarias(_a: argparse.Namespace) -> None:
    """Corre a diario con systemd: desactiva vencidos (tras la gracia) y reinicia la demo."""
    limite = _hoy_mx().toordinal() - DIAS_GRACIA
    async with SessionLocal() as s:
        r = await s.execute(
            update(Negocio)
            .where(
                Negocio.activo,
                ~Negocio.es_demo,
                Negocio.pagado_hasta.is_not(None),
                Negocio.pagado_hasta < date.fromordinal(limite),
            )
            .values(activo=False)
            .returning(Negocio.slug)
        )
        vencidos = r.scalars().all()
        await s.commit()
    print(f"✓ Vencidos desactivados: {', '.join(vencidos) or 'ninguno'}")
    await reset_demo()


# --- Entrada -----------------------------------------------------------------


def _fecha(v: str) -> date:
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise argparse.ArgumentTypeError("usa el formato AAAA-MM-DD") from None


def _intermedio(v: str) -> dict[str, object]:
    sellos, _, premio = v.partition(":")
    if not sellos.strip().isdigit() or not premio.strip():
        raise argparse.ArgumentTypeError('usa el formato SELLOS:PREMIO, ej. "2:1 sticker"')
    return {"sellos": int(sellos), "premio": premio.strip()}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sellify", description="Administración de Sellify")
    sub = p.add_subparsers(dest="comando", required=True)

    c = sub.add_parser("crear-negocio", help="Negocio + dueño + cartel QR (+ certificado)")
    c.add_argument("--slug", required=True, help="subdominio: <slug>.sellos.plicdreft.com")
    c.add_argument("--nombre", required=True)
    c.add_argument("--premio", required=True, help='ej. "1 café gratis"')
    c.add_argument("--email-dueno", required=True)
    c.add_argument("--meta", type=int, default=10, help="sellos para el premio (default 10)")
    c.add_argument(
        "--intermedio", action="append", type=_intermedio, default=[], metavar="SELLOS:PREMIO",
        help='premio antes de la meta, repetible: --intermedio "2:1 sticker"',
    )
    c.add_argument("--horas", type=int, default=4, help="horas mínimas entre sellos (default 4)")
    c.add_argument("--plan", choices=["basico", "pro"], default="basico")
    c.add_argument("--pagado-hasta", type=_fecha)
    c.add_argument("--color-primario")
    c.add_argument("--color-secundario")
    c.add_argument("--color-texto")
    c.add_argument("--icono", help="emoji del sello, ej. ☕")
    c.add_argument("--bienvenida", help="texto de bienvenida")
    c.add_argument("--responsable", help="razón social o nombre del responsable (aviso de privacidad)")
    c.add_argument("--domicilio")
    c.add_argument("--contacto", help="correo o teléfono para derechos ARCO")
    c.add_argument("--demo", action="store_true", help="negocio de demostración (sin límite de horas, cajero público)")
    c.add_argument("--certbot", action="store_true", help="emitir el certificado HTTPS (requiere sudo, en el VPS)")
    c.add_argument("--carteles", default="carteles", help="carpeta de salida del cartel")

    u = sub.add_parser("crear-usuario", help="Agregar cajero o dueño")
    u.add_argument("--slug", required=True)
    u.add_argument("--email", required=True)
    u.add_argument("--rol", choices=["cajero", "dueno"], default="cajero")

    r = sub.add_parser("reset-password", help="Contraseña temporal para un usuario del panel")
    r.add_argument("--slug", required=True)
    r.add_argument("--email", required=True)

    v = sub.add_parser("usuarios", help="Dueño y cajeros de un negocio")
    v.add_argument("--slug", required=True)

    f = sub.add_parser("fijar-password", help="Poner una contraseña elegida (se escribe sin que se vea)")
    f.add_argument("--slug", required=True)
    quien = f.add_mutually_exclusive_group(required=True)
    quien.add_argument("--email", help="un usuario")
    quien.add_argument("--todos", action="store_true", help="todos los usuarios activos del negocio")
    f.add_argument("--rol", choices=["cajero", "dueno"], help="con --todos: solo cajeros o solo dueños")
    f.add_argument("--temporal", action="store_true", help="pedirles cambiarla al entrar")

    for nombre in ("activar-usuario", "desactivar-usuario"):
        x = sub.add_parser(nombre)
        x.add_argument("--slug", required=True)
        x.add_argument("--email", required=True)

    m = sub.add_parser("marcar-pago", help="Registrar pago (y reactivar)")
    m.add_argument("--slug", required=True)
    m.add_argument("--hasta", required=True, type=_fecha)

    for nombre in ("activar", "desactivar"):
        x = sub.add_parser(nombre)
        x.add_argument("--slug", required=True)

    sub.add_parser("listar", help="Negocios, plan y estado de pago")

    k = sub.add_parser("cartel", help="Regenerar el cartel QR de un negocio")
    k.add_argument("--slug", required=True)
    k.add_argument("--carteles", default="carteles")

    sub.add_parser("colores-logo", help="Sacar los colores de los logos ya subidos (una vez)")
    sub.add_parser("reset-demo", help="Borrar clientes del negocio demo")
    sub.add_parser("tareas-diarias", help="Vencimientos + reset demo (lo corre systemd)")
    return p


async def _main(argv: list[str] | None = None) -> None:
    a = _parser().parse_args(argv)
    acciones = {
        "crear-negocio": crear_negocio,
        "crear-usuario": crear_usuario,
        "reset-password": reset_password,
        "usuarios": listar_usuarios,
        "fijar-password": fijar_password,
        "activar-usuario": lambda a: usuario_activo(a, True),
        "desactivar-usuario": lambda a: usuario_activo(a, False),
        "marcar-pago": marcar_pago,
        "activar": lambda a: cambiar_activo(a, True),
        "desactivar": lambda a: cambiar_activo(a, False),
        "listar": listar,
        "cartel": cartel_cmd,
        "colores-logo": colores_logo,
        "reset-demo": reset_demo,
        "tareas-diarias": tareas_diarias,
    }
    try:
        await acciones[a.comando](a)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
