"""Configuración del agente, toda por variables de entorno (.env en la raíz del repo).

Nada hardcodeado: modelo, límites y política de datos salen de acá. Las keys nunca se imprimen.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _cargar_dotenv() -> None:
    """Lee .env sin pisar variables ya definidas. Sin dependencia nueva para un parser de pocas líneas."""
    ruta = RAIZ / ".env"
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        if valor.strip():
            os.environ.setdefault(clave.strip(), valor.strip())


class ConfigInvalida(Exception):
    """Falta una variable o tiene un valor que no sirve. El mensaje nunca incluye el valor."""


def _entero(nombre: str) -> int:
    valor = os.environ.get(nombre, "")
    if not valor.isdigit() or int(valor) <= 0:
        raise ConfigInvalida(f"{nombre} tiene que ser un entero positivo en .env")
    return int(valor)


def _texto(nombre: str) -> str:
    valor = os.environ.get(nombre, "").strip()
    if not valor:
        raise ConfigInvalida(f"Falta {nombre} en .env")
    return valor


@dataclass(frozen=True)
class Config:
    api_key: str
    modelo: str
    max_tool_calls: int
    max_output_tokens: int
    data_collection: str

    def __repr__(self) -> str:  # nunca mostrar la key
        return f"Config(modelo={self.modelo!r}, max_tool_calls={self.max_tool_calls}, ...)"


def cargar(modelo: str | None = None) -> Config:
    _cargar_dotenv()
    politica = os.environ.get("OPENROUTER_DATA_COLLECTION", "deny").strip()
    if politica not in {"deny", "allow"}:
        raise ConfigInvalida("OPENROUTER_DATA_COLLECTION tiene que ser deny o allow en .env")
    return Config(
        api_key=_texto("OPENROUTER_API_KEY"),
        modelo=modelo or _texto("OPENROUTER_MODEL"),
        max_tool_calls=_entero("MAX_TOOL_CALLS"),
        max_output_tokens=_entero("MAX_OUTPUT_TOKENS"),
        data_collection=politica,
    )
