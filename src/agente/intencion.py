"""Detección por reglas de "¿a quién visito esta semana?" y variantes.

Si el mensaje entero es ese pedido, se responde con el mensaje del lunes cacheado, sin llamar al
modelo. Si además pregunta otra cosa ("¿a quién visito y cómo viene Marta?"), va al agente.
"""

from __future__ import annotations

import re

from .charla import normalizar

_INICIO = r"(?:(?:hola|che|mila|y|bueno|dale|ok|entonces|decime|contame)\s)*"
_PEDIDO = (
    r"(?:a quien(?:es)? (?:visito|voy a visitar|tengo que visitar|debo visitar|deberia visitar|conviene visitar"
    r"|visitamos|le toca visita|tengo que ir a ver|voy a ver|veo)"
    r"|(?:que|cuales son las) visitas (?:tengo|hay|me recomendas|me tocan|toca)"
    r"|(?:cuales son las|las) visitas(?: de (?:la|esta) semana)?"
    r"|visitas de (?:la|esta) semana"
    r"|a quien (?:le )?doy bola)"
)
_FIN = r"(?:\s(?:esta semana|la semana|hoy|mila|che))*"

PATRON = re.compile(rf"^{_INICIO}{_PEDIDO}{_FIN}$")


def pide_visitas(mensaje: str) -> bool:
    return bool(PATRON.fullmatch(normalizar(mensaje)))
