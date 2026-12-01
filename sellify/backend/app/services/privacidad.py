"""Aviso de privacidad simplificado (LFPDPPP).

El responsable es cada negocio; Sellify actúa como encargado.
Plantilla base: debe revisarla alguien con conocimiento legal antes de producción.
"""

from app.models import Negocio

_PLANTILLA = """AVISO DE PRIVACIDAD SIMPLIFICADO

{responsable}, con domicilio en {domicilio}, es responsable del tratamiento de los datos personales que nos proporciones en este programa de lealtad.

Datos que recabamos: nombre y número de teléfono.

Finalidad: identificarte en nuestro programa de lealtad, registrar los sellos que acumulas y los premios que canjeas. No usamos tus datos para otras finalidades ni los vendemos.

Encargado: la plataforma Sellify procesa tus datos únicamente por cuenta de {responsable} y para la finalidad anterior.

Derechos ARCO: puedes acceder, rectificar, cancelar u oponerte al tratamiento de tus datos, o revocar tu consentimiento, solicitándolo en {contacto} o directamente en el mostrador del negocio.

Cambios a este aviso: se publicarán en esta misma página."""


def aviso(negocio: Negocio) -> str:
    d = negocio.datos_legales or {}
    return _PLANTILLA.format(
        responsable=d.get("responsable") or negocio.nombre,
        domicilio=d.get("domicilio") or "el domicilio del establecimiento",
        contacto=d.get("contacto") or "el establecimiento",
    )
