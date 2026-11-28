"""Loop del agente: un mensaje del usuario, hasta MAX_TOOL_CALLS consultas y una respuesta.

- Todas las llamadas van con MAX_OUTPUT_TOKENS. La brevedad fuera de tema queda a cargo del prompt.
- Cada resultado de tool vuelve delimitado y marcado como dato, con es_error si falló.
- Parámetros que faltan o sobran (TypeError) se convierten en un error de tool, no en una excepción.
- Agotado el tope, la última llamada va con tool_choice "none": el modelo tiene que responder.
- Los logs guardan metadatos (modelo, tools, tokens, tiempo), nunca el contenido.
"""

from __future__ import annotations

import inspect
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import tools
from tools import ErrorTool

from . import config, openrouter
from .definiciones import DEFINICIONES, FUNCIONES
from .prompt import PROMPT_SISTEMA

log = logging.getLogger("mila.agente")

RESPUESTA_VACIA = "Me trabé armando la respuesta. ¿Me lo preguntás de otra forma?"


@dataclass
class Respuesta:
    texto: str
    modelo: str
    capa: str = "agente"  # "limite" (rechazado antes del modelo), "fija" (capa 1, sin LLM) o "agente"
    tools_usadas: list[str] = field(default_factory=list)
    datos_tools: list[dict] = field(default_factory=list)  # lo que devolvió cada tool (para evaluar y testear)
    tokens_entrada: int = 0
    tokens_salida: int = 0
    costo_usd: float = 0.0
    llamadas_llm: int = 0
    cortada_por_tokens: bool = False


def delimitar(nombre: str, contenido: dict[str, Any]) -> str:
    """Resultado de tool como dato: JSON entre etiquetas. Los "<" del JSON se escapan para que
    ningún valor (un nombre de cliente, por ejemplo) pueda cerrar la etiqueta."""
    cuerpo = json.dumps(contenido, ensure_ascii=False).replace("<", "\\u003c")
    return f'<datos_de_tool nombre="{nombre}">\n{cuerpo}\n</datos_de_tool>'


def _error(mensaje: str) -> dict[str, Any]:
    return {"es_error": True, "error": mensaje}


def contexto_de_datos() -> str:
    """El período de ventas cargado, como dato delimitado para el prompt de sistema ("" si falla)."""
    try:
        return "\n\n" + delimitar("periodo_de_ventas", {"es_error": False, "datos": tools.periodo_de_ventas()})
    except ErrorTool:
        return ""


def ejecutar_tool(llamada: dict, funciones: dict[str, Callable[..., dict]]) -> tuple[str, dict[str, Any]]:
    """Corre una llamada a tool del modelo. Devuelve (nombre, contenido) y nunca levanta."""
    nombre = (llamada.get("function") or {}).get("name") or "desconocida"
    funcion = funciones.get(nombre)
    if funcion is None:
        return nombre, _error("Esa consulta no existe.")
    try:
        argumentos = json.loads((llamada.get("function") or {}).get("arguments") or "{}")
        if not isinstance(argumentos, dict):
            raise ValueError
    except ValueError:
        return nombre, _error("Los datos de la consulta no se entienden.")
    try:
        inspect.signature(funcion).bind(**argumentos)
    except TypeError:
        return nombre, _error("A esa consulta le faltan o le sobran datos.")
    try:
        return nombre, {"es_error": False, "datos": funcion(**argumentos)}
    except ErrorTool as exc:
        return nombre, _error(str(exc))
    except Exception as exc:  # un bug no puede tumbar la conversación ni filtrar detalles
        log.error("tool=%s error=%s", nombre, type(exc).__name__)
        return nombre, _error("No pude hacer esa consulta.")


def responder(
    mensaje: str,
    historial: list[dict] | None = None,
    *,
    modelo: str | None = None,
    funciones: dict[str, Callable[..., dict]] | None = None,
) -> Respuesta:
    cfg = config.cargar(modelo)
    funciones = funciones or FUNCIONES
    sistema = PROMPT_SISTEMA + contexto_de_datos()
    mensajes: list[dict] = [{"role": "system", "content": sistema}, *(historial or []), {"role": "user", "content": mensaje}]
    r = Respuesta(texto="", modelo=cfg.modelo)
    inicio = time.perf_counter()

    while True:
        sin_presupuesto = len(r.tools_usadas) >= cfg.max_tool_calls
        datos = openrouter.completar(
            api_key=cfg.api_key,
            modelo=cfg.modelo,
            mensajes=mensajes,
            tools=DEFINICIONES,
            tool_choice="none" if sin_presupuesto else "auto",
            max_tokens=cfg.max_output_tokens,
            data_collection=cfg.data_collection,
        )
        uso = datos.get("usage") or {}
        r.llamadas_llm += 1
        r.tokens_entrada += uso.get("prompt_tokens", 0)
        r.tokens_salida += uso.get("completion_tokens", 0)
        r.costo_usd += float(uso.get("cost") or 0)

        eleccion = datos["choices"][0]
        mensaje_modelo = eleccion.get("message") or {}
        llamadas = mensaje_modelo.get("tool_calls") or []
        if not llamadas or sin_presupuesto:
            r.texto = (mensaje_modelo.get("content") or "").strip() or RESPUESTA_VACIA
            r.cortada_por_tokens = eleccion.get("finish_reason") == "length"
            break

        mensajes.append({"role": "assistant", "content": mensaje_modelo.get("content"), "tool_calls": llamadas})
        for llamada in llamadas:
            if len(r.tools_usadas) < cfg.max_tool_calls:
                nombre, contenido = ejecutar_tool(llamada, funciones)
                r.tools_usadas.append(nombre)
                r.datos_tools.append(contenido)
            else:
                nombre = (llamada.get("function") or {}).get("name") or "desconocida"
                contenido = _error("Llegaste al tope de consultas para este mensaje: respondé con lo que tenés.")
            mensajes.append({"role": "tool", "tool_call_id": llamada.get("id"), "content": delimitar(nombre, contenido)})

    log.info(
        "respuesta modelo=%s tools=%s llamadas=%d tokens_in=%d tokens_out=%d ms=%d",
        r.modelo, ",".join(r.tools_usadas) or "-", r.llamadas_llm, r.tokens_entrada, r.tokens_salida,
        (time.perf_counter() - inicio) * 1000,
    )
    return r
