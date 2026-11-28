"""Transcripción de audios por OpenRouter, con un modelo que acepta audio (TRANSCRIPCION_MODELO).

Misma key y misma política de datos que el agente. El audio se manda tal cual llega de Telegram
(OGG/Opus). La transcripción es texto del usuario: después pasa por los mismos controles que un
mensaje escrito.
"""

from __future__ import annotations

import base64

from agente import config as config_agente
from agente import openrouter

INSTRUCCION = (
    "Transcribí este audio en español rioplatense, literal. Devolvé solo el texto que se dice, sin "
    "comentarios ni comillas. Si no se entiende o no hay voz, devolvé un texto vacío."
)
MAX_TOKENS = 800  # 2 minutos hablados entran de sobra


def transcribir(audio: bytes, *, modelo: str, formato: str = "ogg") -> str:
    """Devuelve el texto del audio ("" si no hay voz). Levanta ErrorLLM si falla la llamada."""
    cfg = config_agente.cargar()
    datos = openrouter.enviar(cfg.api_key, {
        "model": modelo,
        "max_tokens": MAX_TOKENS,
        "usage": {"include": True},
        "provider": {"data_collection": cfg.data_collection},
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": INSTRUCCION},
            {"type": "input_audio", "input_audio": {"data": base64.b64encode(audio).decode("ascii"), "format": formato}},
        ]}],
    })
    return ((datos["choices"][0].get("message") or {}).get("content") or "").strip()
