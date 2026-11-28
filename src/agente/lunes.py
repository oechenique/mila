"""Mensaje del lunes: se genera una vez por fecha de referencia y se guarda.

Los datos salen de las tools directo (visitas de la semana y clientes perdidos), sin que el modelo
elija qué consultar: así el mensaje siempre se arma con lo mismo. Se le pasan al modelo delimitados
y marcados como datos. El resultado queda en data/cache/lunes-<fecha>.json (ignorado por git) y las
siguientes veces se lee de ahí, sin llamar al modelo.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import tools

from . import config, openrouter
from .definiciones import DEFINICIONES
from .loop import delimitar
from .prompt import PROMPT_SISTEMA

CACHE_DIR = config.RAIZ / "data" / "cache"

PEDIDO = """\
Escribí el mensaje del lunes para el dueño con los datos de abajo. Es la excepción a la regla de las 6 \
líneas: puede tener hasta 12.
- Arrancá con un saludo corto de lunes.
- Contá las visitas en orden: cada una con su motivo, el dato que la justifica y qué hacer.
- Después, la buena noticia.
- Si hay clientes perdidos, mencionalos aparte en una sola línea.
- Cerrá con una pregunta corta para seguir la charla."""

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


def mensaje_del_lunes(*, regenerar: bool = False, modelo: str | None = None) -> dict:
    """Devuelve {"fecha_referencia", "modelo", "texto", "generado_utc", "desde_cache"}."""
    visitas = tools.visitas_de_la_semana()
    fecha = visitas["fecha_referencia"]
    ruta = _ruta(fecha)
    if ruta.exists() and not regenerar:
        guardado = json.loads(ruta.read_text(encoding="utf-8"))
        log.info("lunes fecha=%s desde_cache=si", fecha)
        return {**guardado, "desde_cache": True}

    cfg = config.cargar(modelo)
    datos = (
        delimitar("visitas_de_la_semana", {"es_error": False, "datos": visitas})
        + "\n"
        + delimitar("clientes_perdidos", {"es_error": False, "datos": tools.clientes_perdidos()})
    )
    respuesta = openrouter.completar(
        api_key=cfg.api_key,
        modelo=cfg.modelo,
        mensajes=[{"role": "system", "content": PROMPT_SISTEMA}, {"role": "user", "content": f"{PEDIDO}\n\n{datos}"}],
        tools=DEFINICIONES,
        tool_choice="none",
        max_tokens=cfg.max_output_tokens,
        data_collection=cfg.data_collection,
    )
    texto = ((respuesta["choices"][0].get("message") or {}).get("content") or "").strip()
    if not texto:
        raise openrouter.ErrorLLM(0)

    contenido = {
        "fecha_referencia": fecha,
        "modelo": cfg.modelo,
        "texto": texto,
        "generado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    _guardar(ruta, contenido)
    uso = respuesta.get("usage") or {}
    log.info("lunes fecha=%s desde_cache=no tokens_in=%s tokens_out=%s", fecha, uso.get("prompt_tokens"),
             uso.get("completion_tokens"))
    return {**contenido, "desde_cache": False}
