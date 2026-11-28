"""Configuración del bot, por variables de entorno (.env). El token nunca se imprime."""

from __future__ import annotations

import os
from dataclasses import dataclass

from agente import config as config_agente
from agente.config import ConfigInvalida


@dataclass(frozen=True)
class ConfigBot:
    token: str
    allowlist: frozenset[int]
    transcripcion_proveedor: str | None  # None = audios desactivados
    transcripcion_modelo: str | None

    def __repr__(self) -> str:  # nunca mostrar el token
        return f"ConfigBot(usuarios={len(self.allowlist)}, transcripcion={self.transcripcion_proveedor!r})"


def _allowlist(valor: str) -> frozenset[int]:
    ids = [parte.strip() for parte in valor.split(",") if parte.strip()]
    if not ids or not all(i.isdigit() for i in ids):
        raise ConfigInvalida("TELEGRAM_ALLOWLIST tiene que ser una lista de IDs numéricos separados por coma en .env")
    return frozenset(int(i) for i in ids)


def cargar() -> ConfigBot:
    config_agente._cargar_dotenv()
    proveedor = os.environ.get("TRANSCRIPCION_PROVEEDOR", "").strip() or None
    modelo = os.environ.get("TRANSCRIPCION_MODELO", "").strip() or None
    if proveedor not in {None, "openrouter"}:
        raise ConfigInvalida("TRANSCRIPCION_PROVEEDOR tiene que ser openrouter (o quedar vacío) en .env")
    if proveedor and not modelo:
        raise ConfigInvalida("Falta TRANSCRIPCION_MODELO en .env")
    return ConfigBot(
        token=config_agente._texto("TELEGRAM_BOT_TOKEN"),
        allowlist=_allowlist(os.environ.get("TELEGRAM_ALLOWLIST", "")),
        transcripcion_proveedor=proveedor,
        transcripcion_modelo=modelo if proveedor else None,
    )
