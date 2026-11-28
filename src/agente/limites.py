"""Límites de entrada que se chequean antes de llegar al modelo (CLAUDE.md, sección 5).

- Largo del mensaje: MENSAJE_MAX_CARACTERES.
- Ráfagas: RATE_LIMIT_POR_MINUTO y RATE_LIMIT_POR_DIA por usuario.
- Audios: AUDIO_MAX_SEGUNDOS y AUDIO_MAX_MB; si se pasan, se rechazan sin transcribir (lo usa el bot).

Todo sale de .env. Los mensajes son para el usuario (voseo).
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Callable

from . import config

MINUTO = 60
DIA = 24 * 60 * 60


@dataclass(frozen=True)
class Limites:
    mensaje_max_caracteres: int
    por_minuto: int
    por_dia: int
    audio_max_segundos: int
    audio_max_mb: int


def cargar() -> Limites:
    config._cargar_dotenv()
    return Limites(
        mensaje_max_caracteres=config._entero("MENSAJE_MAX_CARACTERES"),
        por_minuto=config._entero("RATE_LIMIT_POR_MINUTO"),
        por_dia=config._entero("RATE_LIMIT_POR_DIA"),
        audio_max_segundos=config._entero("AUDIO_MAX_SEGUNDOS"),
        audio_max_mb=config._entero("AUDIO_MAX_MB"),
    )


def validar_mensaje(texto: str, limites: Limites, *, sin_tope: bool = False) -> str | None:
    """Devuelve el motivo del rechazo, o None si el mensaje se puede procesar.
    sin_tope=True saltea el largo máximo (para audios transcriptos, acotados por duración)."""
    if not isinstance(texto, str) or not texto.strip():
        return "No me llegó ningún texto. ¿Qué querés saber de tus ventas?"
    if not sin_tope and len(texto) > limites.mensaje_max_caracteres:
        return (f"Tu mensaje es muy largo: mandame hasta {limites.mensaje_max_caracteres} caracteres "
                "y lo vemos.")
    return None


def validar_audio(segundos: float, tamano_bytes: int, limites: Limites) -> str | None:
    """Devuelve el motivo del rechazo, o None si el audio se puede transcribir."""
    if segundos > limites.audio_max_segundos:
        return f"El audio es muy largo: mandame uno de hasta {limites.audio_max_segundos // 60} minutos."
    if tamano_bytes > limites.audio_max_mb * 1024 * 1024:
        return f"El audio pesa demasiado: hasta {limites.audio_max_mb} MB."
    return None


class LimitadorDeRafagas:
    """Ventana deslizante en memoria por usuario: tantos mensajes por minuto y por día."""

    def __init__(self, por_minuto: int, por_dia: int, reloj: Callable[[], float] = time.monotonic) -> None:
        self.por_minuto = por_minuto
        self.por_dia = por_dia
        self._reloj = reloj
        self._mensajes: dict[str, deque[float]] = defaultdict(deque)

    @classmethod
    def desde_limites(cls, limites: Limites) -> "LimitadorDeRafagas":
        return cls(limites.por_minuto, limites.por_dia)

    def permitir(self, usuario: str) -> str | None:
        """Registra el mensaje si entra. Devuelve el motivo del rechazo, o None si entra."""
        ahora = self._reloj()
        mensajes = self._mensajes[usuario]
        while mensajes and ahora - mensajes[0] >= DIA:
            mensajes.popleft()
        if len(mensajes) >= self.por_dia:
            return "Por hoy llegamos al tope de mensajes. Mañana seguimos."
        if sum(1 for t in mensajes if ahora - t < MINUTO) >= self.por_minuto:
            return "Vas muy rápido: esperá un minuto y seguimos."
        mensajes.append(ahora)
        return None
