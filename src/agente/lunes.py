"""Mensaje del lunes: se arma una vez por fecha de referencia y se guarda.

Lo arma el código (agente/formato.py) con los datos de las tools, con el tono del prototipo: emoji
de urgencia, el cliente más en riesgo marcado y una indicación concreta por cliente. No llama al
modelo: sale siempre igual, sin costo y sin riesgo de inventar. El resultado queda en
data/cache/lunes-<fecha>.json (ignorado por git) y las siguientes veces se lee de ahí.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import tools

from . import config, formato

CACHE_DIR = config.RAIZ / "data" / "cache"

log = logging.getLogger("mila.agente")


def _ruta(fecha_referencia: str) -> Path:
    return CACHE_DIR / f"lunes-{fecha_referencia}.json"


def _guardar(ruta: Path, contenido: dict) -> None:
    """Escritura atómica: o queda el archivo completo o no queda nada."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, temporal = tempfile.mkstemp(dir=ruta.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as archivo:
        json.dump(contenido, archivo, ensure_ascii=False, indent=2)
    os.replace(temporal, ruta)


def mensaje_del_lunes(*, regenerar: bool = False) -> dict:
    """Devuelve {"fecha_referencia", "texto", "generado_utc", "desde_cache"}."""
    visitas = tools.visitas_de_la_semana()
    fecha = visitas["fecha_referencia"]
    ruta = _ruta(fecha)
    if ruta.exists() and not regenerar:
        guardado = json.loads(ruta.read_text(encoding="utf-8"))
        log.info("lunes fecha=%s desde_cache=si", fecha)
        return {**guardado, "desde_cache": True}

    contenido = {
        "fecha_referencia": fecha,
        "texto": formato.mensaje_visitas(visitas, tools.clientes_perdidos()),
        "generado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _guardar(ruta, contenido)
    log.info("lunes fecha=%s desde_cache=no", fecha)
    return {**contenido, "desde_cache": False}
