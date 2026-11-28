"""Punto de entrada de un mensaje: límites, capa 1, visitas y recién ahí el agente.

1. Ráfagas por usuario (si hay limitador) y largo máximo del mensaje: se rechazan sin llamar al modelo.
   Un audio transcripto no tiene tope de caracteres: ya viene acotado por AUDIO_MAX_SEGUNDOS.
2. Capa 1: saludos, gracias, "¿quién sos?" y "¿para qué me servís?" con respuestas fijas, sin LLM.
3. "¿A quién visito esta semana?" y variantes: el mensaje del lunes cacheado, sin LLM. Si ya se mandó
   en esta conversación, no se repite: una frase y el paso siguiente.
4. Todo lo demás va al agente (capa 2).
"""

from __future__ import annotations

from typing import Callable

import tools

from . import charla, formato, intencion, limites
from .loop import Respuesta, responder
from .lunes import mensaje_del_lunes


def ya_se_mando(texto: str, historial: list[dict] | None) -> bool:
    return any(m.get("role") == "assistant" and m.get("content") == texto for m in historial or [])


def visitas(historial: list[dict] | None = None) -> Respuesta:
    """La respuesta a "¿a quién visito?": el mensaje del lunes, o un resumen si ya se mandó."""
    texto = mensaje_del_lunes()["texto"]
    if ya_se_mando(texto, historial):
        texto = formato.resumen_repetido(tools.visitas_de_la_semana())
    return Respuesta(texto=texto, modelo="", capa="visitas")


def atender(
    mensaje: str,
    historial: list[dict] | None = None,
    *,
    usuario: str = "consola",
    origen: str = "texto",  # "texto" o "audio"
    limitador: limites.LimitadorDeRafagas | None = None,
    modelo: str | None = None,
    funciones: dict[str, Callable[..., dict]] | None = None,
) -> Respuesta:
    lim = limites.cargar()
    if limitador is not None:
        rechazo = limitador.permitir(usuario)
        if rechazo:
            return Respuesta(texto=rechazo, modelo="", capa="limite")
    rechazo = limites.validar_mensaje(mensaje, lim, sin_tope=origen == "audio")
    if rechazo:
        return Respuesta(texto=rechazo, modelo="", capa="limite")

    fija = charla.respuesta_fija(mensaje)
    if fija:
        return Respuesta(texto=fija, modelo="", capa="fija")

    if intencion.pide_visitas(mensaje):
        return visitas(historial)

    return responder(mensaje, historial, modelo=modelo, funciones=funciones)
