from typing import Any, NoReturn

from fastapi import HTTPException


def error(status: int, codigo: str, **extra: Any) -> NoReturn:
    """Errores con formato fijo {"detail": {"codigo": ..., ...}} que el frontend traduce."""
    raise HTTPException(status_code=status, detail={"codigo": codigo, **extra})
