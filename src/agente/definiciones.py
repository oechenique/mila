"""Las tools de Mila en el formato compatible con OpenAI que acepta OpenRouter."""

from __future__ import annotations

from typing import Any, Callable

import tools

from . import formato

_SIN_PARAMETROS = {"type": "object", "properties": {}, "additionalProperties": False}


def _con_texto(campo: str, descripcion: str) -> dict:
    return {
        "type": "object",
        "properties": {campo: {"type": "string", "description": descripcion, "minLength": 2, "maxLength": 80}},
        "required": [campo],
        "additionalProperties": False,
    }


def _tool(nombre: str, descripcion: str, parametros: dict) -> dict:
    return {"type": "function", "function": {"name": nombre, "description": descripcion, "parameters": parametros}}


DEFINICIONES: list[dict] = [
    _tool(
        "visitas_de_la_semana",
        "A quién visitar esta semana: las 3 visitas más urgentes con su motivo y la buena noticia (el cliente que más crece).",
        _SIN_PARAMETROS,
    ),
    _tool(
        "detalle_cliente",
        "Cómo viene un cliente: cada cuánto compra, días sin comprar, variación de volumen, productos que dejó y si está perdido.",
        _con_texto("nombre", "Nombre o parte del nombre del cliente, por ejemplo 'Don Juan'."),
    ),
    _tool(
        "como_vengo_este_mes",
        "Cómo viene el mes en curso contra el anterior (monto, pedidos, clientes activos y ticket promedio) "
        "y desde qué mes hay ventas cargadas.",
        _SIN_PARAMETROS,
    ),
    _tool(
        "precios_producto",
        "Precio promedio por mes de un producto y cuánto varió.",
        _con_texto("producto", "Nombre o parte del nombre del producto, por ejemplo 'yerba'."),
    ),
    _tool(
        "clientes_perdidos",
        "Clientes que dejaron de comprar hace mucho (más de 6 veces su frecuencia habitual).",
        _SIN_PARAMETROS,
    ),
]


def visitas_de_la_semana(**extra: Any) -> dict[str, Any]:
    """Las visitas de la tool más las líneas ya armadas con el tono de Mila, para copiarlas tal cual."""
    visitas = tools.visitas_de_la_semana(**extra)
    return {**visitas, "lineas_para_mostrar": formato.lineas_visitas(visitas)}


FUNCIONES: dict[str, Callable[..., dict[str, Any]]] = {
    "visitas_de_la_semana": visitas_de_la_semana,
    "detalle_cliente": tools.detalle_cliente,
    "como_vengo_este_mes": tools.como_vengo_este_mes,
    "precios_producto": tools.precios_producto,
    "clientes_perdidos": tools.clientes_perdidos,
}
