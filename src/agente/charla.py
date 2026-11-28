"""Capa 1 de charla: respuestas fijas sin LLM (CLAUDE.md, Etapa 4, "Personalidad y charla").

Saludos, gracias, "¿quién sos?" y "¿para qué me servís?". Se detectan por reglas simples sobre el
mensaje entero: si además pregunta algo ("hola, ¿a quién visito?"), no es capa 1 y va al agente.
Cada caso tiene 3 variantes que rotan.
"""

from __future__ import annotations

import itertools
import re
import unicodedata

_MILA = r"(?: mila)?"

PATRONES: dict[str, re.Pattern] = {
    "saludo": re.compile(
        rf"^(?:hola|holis|buenas|buen dia|buenos dias|buenas tardes|buenas noches|hey|que tal){_MILA}"
        rf"(?: (?:que tal|como andas|como va|como estas|todo bien))?{_MILA}$"
    ),
    "gracias": re.compile(
        rf"^(?:(?:genial|joya|buenisimo|barbaro|perfecto|dale|ok|listo) )?(?:(?:muchas|mil) )?gracias{_MILA}"
        r"(?: (?:genia|crack|capa|che))?$"
    ),
    "quien_sos": re.compile(rf"^(?:y )?(?:vos )?(?:quien sos|que sos)(?: vos)?{_MILA}$"),
    "para_que": re.compile(
        rf"^(?:y )?(?:para que (?:me )?(?:servis|sirve esto|sirves)|que (?:podes|sabes) hacer|que haces"
        rf"|en que me (?:podes )?ayudar|como me (?:podes )?ayudar){_MILA}$"
    ),
}

RESPUESTAS: dict[str, list[str]] = {
    "saludo": [
        "¡Hola! Acá Mila. ¿Arrancamos por las visitas de la semana o querés saber cómo viene el mes?",
        "¡Buenas! ¿Qué miramos hoy: a quién visitar, cómo viene el mes o algún cliente?",
        "¡Hola, hola! Contame qué necesitás de tus ventas y lo vemos.",
    ],
    "gracias": [
        "¡De nada! Cuando quieras seguimos.",
        "Para eso estoy. Si querés, miramos otro cliente.",
        "¡Un gusto! Acá estoy para lo que necesites de tus ventas.",
    ],
    "quien_sos": [
        "Soy Mila, tu aliada comercial. Leo tus ventas y te digo a quién visitar y por qué, sin tableros.",
        "Soy Mila: miro tus ventas y te paso el dato justo para decidir. Todos los lunes te digo a quién visitar.",
        "Me llamo Mila. Leo tus ventas y te doy criterio: a quién visitar, quién se está enfriando y quién crece.",
    ],
    "para_que": [
        "Te digo a quién visitar cada semana y por qué. También te cuento cómo viene un cliente, el mes o un "
        "precio. Probá con «¿a quién visito esta semana?».",
        "Sirvo para que no se te escape ningún cliente: veo quién dejó de comprar, quién bajó y quién crece. "
        "Preguntame por un cliente o por el mes.",
        "Leo tus ventas y te doy criterio: visitas de la semana, clientes que se enfrían, cómo viene el mes y "
        "precios de productos.",
    ],
}

_ROTACION = {caso: itertools.cycle(variantes) for caso, variantes in RESPUESTAS.items()}


def normalizar(mensaje: str) -> str:
    """Minúsculas, sin acentos, sin signos ni emojis, espacios simples."""
    plano = unicodedata.normalize("NFKD", mensaje).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plano).split())


def detectar(mensaje: str) -> str | None:
    """El caso de capa 1 del mensaje (saludo, gracias, quien_sos, para_que), o None."""
    normalizado = normalizar(mensaje)
    for caso, patron in PATRONES.items():
        if patron.fullmatch(normalizado):
            return caso
    return None


def respuesta_fija(mensaje: str) -> str | None:
    """La respuesta fija para el mensaje, rotando variantes, o None si no es capa 1."""
    caso = detectar(mensaje)
    return next(_ROTACION[caso]) if caso else None
