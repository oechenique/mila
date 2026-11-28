"""Cliente mínimo de OpenRouter (chat completions, formato OpenAI) con la librería estándar.

Pide solo proveedores con la política de datos configurada (deny = no retienen para entrenar) y
el costo real de cada llamada. Los errores salen genéricos: el log guarda solo el estado HTTP.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT_SEGUNDOS = 60

log = logging.getLogger("mila.agente")


class ErrorLLM(Exception):
    """Falló la llamada al modelo. `estado` es el código HTTP (0 si no hubo respuesta)."""

    def __init__(self, estado: int) -> None:
        super().__init__("No pude pensar la respuesta en este momento. Probá de nuevo en un rato.")
        self.estado = estado


def enviar(api_key: str, cuerpo: dict[str, Any]) -> dict[str, Any]:
    """Manda un pedido de chat completions tal cual. Errores genéricos; el log guarda solo el estado."""
    modelo = cuerpo.get("model")
    pedido = urllib.request.Request(
        URL,
        data=json.dumps(cuerpo).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        log.warning("llm modelo=%s estado=%s", modelo, exc.code)
        raise ErrorLLM(exc.code) from None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        log.warning("llm modelo=%s error=%s", modelo, type(exc).__name__)
        raise ErrorLLM(0) from None

    if "error" in datos or not datos.get("choices"):
        estado = (datos.get("error") or {}).get("code", 0)
        log.warning("llm modelo=%s estado=%s", modelo, estado)
        raise ErrorLLM(estado if isinstance(estado, int) else 0)
    return datos


def completar(
    *,
    api_key: str,
    modelo: str,
    mensajes: list[dict],
    tools: list[dict],
    tool_choice: str,
    max_tokens: int,
    data_collection: str,
) -> dict[str, Any]:
    return enviar(api_key, {
        "model": modelo,
        "messages": mensajes,
        "tools": tools,
        "tool_choice": tool_choice,
        "max_tokens": max_tokens,
        "usage": {"include": True},
        "provider": {"data_collection": data_collection},
    })
