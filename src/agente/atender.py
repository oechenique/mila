"""Punto de entrada de un mensaje: límites, capa 1 de charla y recién ahí el agente.

1. Ráfagas por usuario (si hay limitador) y largo máximo del mensaje: se rechazan sin llamar al modelo.
2. Capa 1: saludos, gracias, "¿quién sos?" y "¿para qué me servís?" con respuestas fijas, sin LLM.
3. Todo lo demás va al agente (capa 2).
"""

from __future__ import annotations

from typing import Callable

from . import charla, limites
from .loop import Respuesta, responder


def atender(
    mensaje: str,
    historial: list[dict] | None = None,
    *,
    usuario: str = "consola",
    limitador: limites.LimitadorDeRafagas | None = None,
    modelo: str | None = None,
    funciones: dict[str, Callable[..., dict]] | None = None,
) -> Respuesta:
    lim = limites.cargar()
    if limitador is not None:
        rechazo = limitador.permitir(usuario)
        if rechazo:
            return Respuesta(texto=rechazo, modelo="", capa="limite")
    rechazo = limites.validar_mensaje(mensaje, lim)
    if rechazo:
        return Respuesta(texto=rechazo, modelo="", capa="limite")

    fija = charla.respuesta_fija(mensaje)
    if fija:
        return Respuesta(texto=fija, modelo="", capa="fija")

    return responder(mensaje, historial, modelo=modelo, funciones=funciones)
