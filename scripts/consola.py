"""Chatear con Mila desde la consola, con los datos del pipeline.

    python scripts/consola.py               # charla
    python scripts/consola.py --lunes       # mensaje del lunes (desde el cache si ya está)
    python scripts/consola.py --lunes --regenerar
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from agente import atender, limites, mensaje_del_lunes  # noqa: E402
from agente.config import ConfigInvalida  # noqa: E402
from agente.openrouter import ErrorLLM  # noqa: E402
from tools import ErrorTool  # noqa: E402

TURNOS_DE_HISTORIAL = 10


def main() -> None:
    parser = argparse.ArgumentParser(description="Chatear con Mila desde la consola.")
    parser.add_argument("--lunes", action="store_true", help="muestra el mensaje del lunes")
    parser.add_argument("--regenerar", action="store_true", help="con --lunes, lo genera de nuevo")
    args = parser.parse_args()

    try:
        if args.lunes:
            lunes = mensaje_del_lunes(regenerar=args.regenerar)
            origen = "guardado" if lunes["desde_cache"] else "recién generado"
            print(f"[mensaje del lunes {lunes['fecha_referencia']}, {origen}]\n\n{lunes['texto']}")
            return

        limitador = limites.LimitadorDeRafagas.desde_limites(limites.cargar())
        historial: list[dict] = []
        print("Mila: ¡Hola! Preguntame por tus ventas. Para salir, escribí «salir».")
        while True:
            try:
                mensaje = input("Vos: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if mensaje.lower() in {"salir", "chau"}:
                break
            r = atender(mensaje, historial, limitador=limitador)
            print(f"Mila: {r.texto}\n")
            if r.capa == "agente":
                historial += [{"role": "user", "content": mensaje}, {"role": "assistant", "content": r.texto}]
                historial = historial[-2 * TURNOS_DE_HISTORIAL:]
    except (ConfigInvalida, ErrorLLM, ErrorTool) as exc:
        print(f"Error: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
