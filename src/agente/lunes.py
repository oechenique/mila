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

PEDIDO = """Escribí el mensaje del lunes para el dueño con los datos de abajo. Es la excepción a la regla de las 6 líneas: puede tener hasta 12.
- Arrancá con "Esta semana te recomiendo N visitas:" (N = cuántas visitas hay en los datos).
- Cada visita en su línea, numerada: el nombre en negrita, su emoji de urgencia (viene en el dato "urgencia"), el dato que la justifica dicho como persona y una indicación concreta de qué hacer.
- Al cliente con "mas_en_riesgo" le decís que es tu cliente más en riesgo.
- Después la buena noticia, si hay.
- Si hay clientes perdidos, una sola línea aparte.
- Cerrá con una pregunta corta que invite solo a lo que sabés hacer.

Ejemplo de TONO (los nombres y números del ejemplo no son los de este negocio: usá solo los datos de abajo):
Esta semana te recomiendo 3 visitas:
1. **Almacén Ejemplo** 🔴 Te compraba todas las semanas y hace 5 semanas que no te pide nada. Es tu cliente más en riesgo. Pasá vos, no el preventista.
2. **Autoservicio Ejemplo** 🟠 Hace 3 semanas que no compra, cuando lo normal es cada 10 días. Un llamado alcanza.
3. **Kiosco Ejemplo** 🟡 Te sigue comprando, pero menos que antes. Dejó de llevar las gaseosas de 2,25 L: preguntale si se las está trayendo otro.
Y una buena: **Despensa Ejemplo** viene creciendo. Es buena candidata para ofrecerle productos nuevos."""

# Urgencia por motivo, como en el prototipo. Se agrega en código para que no dependa del modelo.
URGENCIA = {
    "Dejó de comprar": "🔴",
    "Viene atrasado": "🟠",
    "Dejó de llevar productos": "🟡",
    "Bajó el volumen": "🟡",
}


def _con_urgencia(visitas: dict) -> dict:
    """Suma a cada visita su emoji de urgencia y marca la primera como la más en riesgo."""
    marcadas = [
        {**v, "urgencia": URGENCIA.get(v["motivo"], "🟡"), "mas_en_riesgo": i == 0}
        for i, v in enumerate(visitas["visitas"])
    ]
    return {**visitas, "visitas": marcadas}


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
        delimitar("visitas_de_la_semana", {"es_error": False, "datos": _con_urgencia(visitas)})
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
