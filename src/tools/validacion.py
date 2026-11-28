"""Validación de los parámetros de las tools. Los mensajes son para el usuario (voseo)."""

from __future__ import annotations

import re
from typing import Any

from .errores import ParametroInvalido

LARGO_MINIMO = 2
LARGO_MAXIMO = 80
# Letras (con acentos), números, espacios y la puntuación que aparece en nombres de comercios y productos.
_PERMITIDOS = re.compile(r"^[\w .,'&()/°ºª+-]+$")


def texto(valor: Any, campo: str) -> str:
    """Un nombre de cliente o producto: texto corto, sin caracteres raros. Devuelve el texto limpio."""
    if not isinstance(valor, str):
        raise ParametroInvalido(f"El {campo} tiene que ser un texto.")
    limpio = " ".join(valor.split())
    if len(limpio) < LARGO_MINIMO:
        raise ParametroInvalido(f"Decime el {campo} con al menos {LARGO_MINIMO} letras.")
    if len(limpio) > LARGO_MAXIMO:
        raise ParametroInvalido(f"El {campo} es demasiado largo: hasta {LARGO_MAXIMO} caracteres.")
    if not _PERMITIDOS.match(limpio) or "_" in limpio:
        raise ParametroInvalido(f"El {campo} tiene caracteres que no reconozco.")
    return limpio


def sin_parametros(extra: dict[str, Any]) -> None:
    """Para las tools que no llevan parámetros: rechaza cualquiera que llegue."""
    if extra:
        raise ParametroInvalido("Esta consulta no lleva parámetros.")
