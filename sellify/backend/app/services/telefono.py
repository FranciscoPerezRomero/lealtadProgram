import re


def normalizar(telefono: str) -> str:
    """Normaliza un teléfono mexicano a E.164 (+52 + 10 dígitos).

    Acepta "55 1234 5678", "+52 55-1234-5678", "5215512345678" (prefijo móvil antiguo).
    Lanza ValueError si no es un número de 10 dígitos válido.
    """
    digitos = re.sub(r"\D", "", telefono)
    if len(digitos) == 13 and digitos.startswith("521"):
        digitos = digitos[3:]
    elif len(digitos) == 12 and digitos.startswith("52"):
        digitos = digitos[2:]
    if len(digitos) != 10 or digitos[0] in "01":
        raise ValueError("teléfono inválido")
    return f"+52{digitos}"


def enmascarar(telefono_e164: str) -> str:
    """+525512345678 → ••• ••• 5678 (lo que ve el cajero)."""
    return f"••• ••• {telefono_e164[-4:]}"
