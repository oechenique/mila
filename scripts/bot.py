"""Levanta el bot de Telegram de Mila (long polling). Cortar con Ctrl+C.

    python scripts/bot.py
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from agente import limites  # noqa: E402
from agente.config import ConfigInvalida  # noqa: E402
from bot import config  # noqa: E402
from bot.mila_bot import MilaBot, silenciar_logs_con_token  # noqa: E402


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    silenciar_logs_con_token()
    try:
        cfg = config.cargar()
        lim = limites.cargar()
    except ConfigInvalida as exc:
        print(f"Error: {exc}")
        sys.exit(1)
    audios = "con audios" if cfg.transcripcion_modelo else "sin audios (falta TRANSCRIPCION_PROVEEDOR)"
    print(f"Mila en Telegram: {len(cfg.allowlist)} usuario(s) habilitado(s), {audios}. Ctrl+C para cortar.")
    MilaBot(cfg, lim).aplicacion().run_polling()


if __name__ == "__main__":
    main()
