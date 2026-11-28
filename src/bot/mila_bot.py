"""Bot de Telegram "Mila": texto y audios, solo para los usuarios de la allowlist.

- Un usuario fuera de la allowlist recibe un mensaje genérico y no llega al agente.
- Los comandos (/start, /lunes) nunca pasan por el agente, aunque lleguen como texto sin la marca de
  comando de Telegram. Un comando desconocido recibe un aviso. Los mensajes editados se ignoran.
- Ráfagas: se cuentan todos los mensajes del usuario (texto y audio) antes de gastar nada.
- Audios: duración y tamaño se chequean con los datos de Telegram, antes de descargar. Si se pasan,
  se rechazan sin transcribir.
- Los logs guardan metadatos (usuario, tipo de mensaje, capa, tools, tiempos), nunca el contenido.
"""

from __future__ import annotations

import asyncio
import html
import logging
import re
import time
from collections import defaultdict

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from agente import atender, limites, mensaje_del_lunes
from agente.openrouter import ErrorLLM
from tools import ErrorTool

from . import transcripcion
from .config import ConfigBot

log = logging.getLogger("mila.bot")

NO_HABILITADO = "Hola. Este es un bot privado y tu usuario no está habilitado."
ERROR_GENERICO = "Se me complicó responderte ahora. Probá de nuevo en un rato."
SIN_AUDIOS = "Por ahora no puedo escuchar audios. Escribime y lo vemos."
AUDIO_VACIO = "No llegué a entender el audio. ¿Me lo escribís?"
OTRO_TIPO = "Por ahora leo texto y audios. Escribime o mandame un audio."
COMANDO_DESCONOCIDO = "No conozco ese comando. Probá /lunes o preguntame directamente."
BIENVENIDA = (
    "¡Hola! Soy Mila, tu aliada comercial. Leo tus ventas y te digo a quién visitar y por qué. "
    "Preguntame «¿a quién visito esta semana?» o mandá /lunes para el resumen de la semana."
)
TURNOS_DE_HISTORIAL = 10


def formatear(texto: str) -> str:
    """Texto de Mila a HTML de Telegram: escapa todo y pasa **negrita** a <b>negrita</b>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(texto))


class MilaBot:
    def __init__(self, cfg: ConfigBot, lim: limites.Limites) -> None:
        self.cfg = cfg
        self.limites = lim
        self.limitador = limites.LimitadorDeRafagas.desde_limites(lim)
        self.historiales: dict[int, list[dict]] = defaultdict(list)

    # Acceso

    async def _habilitado(self, update: Update) -> bool:
        usuario = update.effective_user
        if usuario is not None and usuario.id in self.cfg.allowlist:
            return True
        log.info("rechazado usuario=%s", usuario.id if usuario else "-")
        if update.effective_message is not None:
            await update.effective_message.reply_text(NO_HABILITADO)
        return False

    async def _responder(self, update: Update, texto: str) -> None:
        await update.effective_message.reply_text(formatear(texto), parse_mode=ParseMode.HTML)

    async def _contestar(self, update: Update, texto: str, origen: str) -> None:
        """Pasa el texto por el agente (sin volver a contar la ráfaga) y responde."""
        usuario = update.effective_user.id
        inicio = time.perf_counter()
        try:
            r = await asyncio.to_thread(atender, texto, list(self.historiales[usuario]), usuario=str(usuario), origen=origen)
        except (ErrorLLM, ErrorTool) as exc:
            log.warning("error usuario=%s tipo=%s", usuario, type(exc).__name__)
            await self._responder(update, str(exc))
            return
        except Exception as exc:  # nada de detalles al usuario
            log.error("error usuario=%s tipo=%s", usuario, type(exc).__name__)
            await self._responder(update, ERROR_GENERICO)
            return
        if r.capa in {"agente", "visitas"}:
            self._recordar(usuario, texto, r.texto)
        log.info("respuesta usuario=%s origen=%s capa=%s tools=%s ms=%d", usuario, origen, r.capa,
                 ",".join(r.tools_usadas) or "-", (time.perf_counter() - inicio) * 1000)
        await self._responder(update, r.texto)

    def _recordar(self, usuario: int, pregunta: str, respuesta: str) -> None:
        historial = self.historiales[usuario] + [{"role": "user", "content": pregunta}, {"role": "assistant", "content": respuesta}]
        self.historiales[usuario] = historial[-2 * TURNOS_DE_HISTORIAL:]

    def _rafaga(self, update: Update) -> str | None:
        return self.limitador.permitir(str(update.effective_user.id))

    # Handlers

    async def inicio(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if await self._habilitado(update):
            await self._responder(update, BIENVENIDA)

    async def lunes(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._habilitado(update):
            return
        if rechazo := self._rafaga(update):
            await self._responder(update, rechazo)
            return
        try:
            resultado = await asyncio.to_thread(mensaje_del_lunes)
        except (ErrorLLM, ErrorTool) as exc:
            log.warning("lunes error=%s", type(exc).__name__)
            await self._responder(update, str(exc))
            return
        log.info("lunes usuario=%s desde_cache=%s", update.effective_user.id, resultado["desde_cache"])
        self._recordar(update.effective_user.id, "Mandame el mensaje del lunes.", resultado["texto"])
        await self._responder(update, resultado["texto"])

    async def comando_como_texto(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Un mensaje que empieza con "/": se resuelve como comando, nunca va al agente."""
        palabra = (update.effective_message.text or "").strip().split(maxsplit=1)[0].lower()
        comando = palabra.lstrip("/").split("@", 1)[0]
        if comando == "start":
            await self.inicio(update, context)
        elif comando == "lunes":
            await self.lunes(update, context)
        elif await self._habilitado(update):
            await self._responder(update, COMANDO_DESCONOCIDO)

    async def texto(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._habilitado(update):
            return
        if rechazo := self._rafaga(update):
            await self._responder(update, rechazo)
            return
        texto = update.effective_message.text or ""
        if texto.lstrip().startswith("/"):  # por si algún filtro deja pasar un comando
            await self.comando_como_texto(update, context)
            return
        await self._contestar(update, texto, origen="texto")

    async def audio(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not await self._habilitado(update):
            return
        if rechazo := self._rafaga(update):
            await self._responder(update, rechazo)
            return
        if not self.cfg.transcripcion_modelo:
            await self._responder(update, SIN_AUDIOS)
            return
        mensaje = update.effective_message
        archivo = mensaje.voice or mensaje.audio
        rechazo = limites.validar_audio(archivo.duration or 0, archivo.file_size or 0, self.limites)
        if rechazo:
            log.info("audio rechazado usuario=%s segundos=%s bytes=%s", update.effective_user.id, archivo.duration, archivo.file_size)
            await self._responder(update, rechazo)
            return
        try:
            descargado = await archivo.get_file()
            contenido = bytes(await descargado.download_as_bytearray())
            if rechazo := limites.validar_audio(0, len(contenido), self.limites):  # por si el metadato mentía
                await self._responder(update, rechazo)
                return
            texto = await asyncio.to_thread(transcripcion.transcribir, contenido, modelo=self.cfg.transcripcion_modelo)
        except ErrorLLM as exc:
            log.warning("transcripcion error=%s estado=%s", type(exc).__name__, exc.estado)
            await self._responder(update, SIN_AUDIOS)
            return
        if not texto:
            await self._responder(update, AUDIO_VACIO)
            return
        await self._contestar(update, texto, origen="audio")

    async def otro(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if await self._habilitado(update):
            await self._responder(update, OTRO_TIPO)

    def aplicacion(self) -> Application:
        app = Application.builder().token(self.cfg.token).build()
        for handler in self.handlers():
            app.add_handler(handler)
        return app

    def handlers(self) -> list:
        """En un mismo grupo, python-telegram-bot corre solo el primero que coincide: el orden importa."""
        nuevo = filters.UpdateType.MESSAGE  # los mensajes editados no disparan respuestas
        es_comando = filters.COMMAND | filters.Regex(r"^\s*/")
        return [
            CommandHandler("start", self.inicio, filters=nuevo),
            CommandHandler("lunes", self.lunes, filters=nuevo),
            MessageHandler(nuevo & filters.TEXT & es_comando, self.comando_como_texto),
            MessageHandler(nuevo & filters.TEXT, self.texto),
            MessageHandler(nuevo & (filters.VOICE | filters.AUDIO), self.audio),
            MessageHandler(nuevo, self.otro),
        ]


def silenciar_logs_con_token() -> None:
    """httpx y python-telegram-bot loguean las URLs de la API de Telegram, que llevan el token."""
    for nombre in ("httpx", "httpcore", "telegram", "apscheduler"):
        logging.getLogger(nombre).setLevel(logging.WARNING)
