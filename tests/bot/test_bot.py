"""El bot con updates de Telegram simulados: allowlist, audios, ráfagas y logs."""

import asyncio
import logging
from types import SimpleNamespace

import pytest

from agente import limites
from agente.config import ConfigInvalida
from agente.loop import Respuesta
from bot import config, mila_bot
from bot.config import ConfigBot

HABILITADO = 111
DESCONOCIDO = 999


class Mensaje:
    def __init__(self, texto=None, voice=None):
        self.text = texto
        self.voice = voice
        self.audio = None
        self.respuestas = []

    async def reply_text(self, texto, **_):
        self.respuestas.append(texto)


class Audio:
    def __init__(self, segundos, tamano, contenido=b"ogg"):
        self.duration = segundos
        self.file_size = tamano
        self.contenido = contenido
        self.descargado = False

    async def get_file(self):
        self.descargado = True
        audio = self

        class Archivo:
            async def download_as_bytearray(self):
                return bytearray(audio.contenido)
        return Archivo()


def _update(usuario, texto=None, voice=None):
    return SimpleNamespace(effective_user=SimpleNamespace(id=usuario), effective_message=Mensaje(texto, voice))


def _bot(transcripcion="google/gemini-3.5-flash-lite", por_minuto=10):
    cfg = ConfigBot(token="123:falso", allowlist=frozenset({HABILITADO}),
                    transcripcion_proveedor="openrouter" if transcripcion else None, transcripcion_modelo=transcripcion)
    lim = limites.Limites(mensaje_max_caracteres=1000, por_minuto=por_minuto, por_dia=200,
                          audio_max_segundos=120, audio_max_mb=5)
    return mila_bot.MilaBot(cfg, lim)


@pytest.fixture
def sin_agente(monkeypatch):
    def prohibido(*_, **__):
        raise AssertionError("no tendría que llegar al agente")
    monkeypatch.setattr(mila_bot, "atender", prohibido)
    monkeypatch.setattr(mila_bot.transcripcion, "transcribir", prohibido)


@pytest.fixture
def agente_falso(monkeypatch):
    llamadas = []

    def atender(texto, historial, **kwargs):
        llamadas.append((texto, kwargs))
        return Respuesta(texto=f"**Respuesta** a {texto}", modelo="falso", capa="agente")
    monkeypatch.setattr(mila_bot, "atender", atender)
    return llamadas


def _correr(corrutina):
    asyncio.run(corrutina)


# Allowlist

def test_usuario_no_habilitado_recibe_mensaje_generico(sin_agente):
    update = _update(DESCONOCIDO, texto="¿A quién visito esta semana?")
    _correr(_bot().texto(update, None))
    assert update.effective_message.respuestas == [mila_bot.NO_HABILITADO]


def test_usuario_no_habilitado_no_descarga_audios(sin_agente):
    audio = Audio(10, 1000)
    update = _update(DESCONOCIDO, voice=audio)
    _correr(_bot().audio(update, None))
    assert update.effective_message.respuestas == [mila_bot.NO_HABILITADO]
    assert not audio.descargado


@pytest.mark.parametrize("handler", ["inicio", "lunes", "otro"])
def test_usuario_no_habilitado_en_comandos(sin_agente, handler):
    update = _update(DESCONOCIDO, texto="/start")
    _correr(getattr(_bot(), handler)(update, None))
    assert update.effective_message.respuestas == [mila_bot.NO_HABILITADO]


def test_usuario_habilitado_llega_al_agente(agente_falso):
    update = _update(HABILITADO, texto="¿A quién visito?")
    _correr(_bot().texto(update, None))
    assert agente_falso[0][0] == "¿A quién visito?"
    assert update.effective_message.respuestas == ["<b>Respuesta</b> a ¿A quién visito?"]


def test_capa_1_sin_llm_desde_telegram(sin_llm):
    update = _update(HABILITADO, texto="gracias")
    _correr(_bot().texto(update, None))
    assert update.effective_message.respuestas and "<b>" not in update.effective_message.respuestas[0]


# Audios

def test_audio_de_20_minutos_se_rechaza_sin_descargar(sin_agente):
    audio = Audio(20 * 60, 3 * 1024 * 1024)
    update = _update(HABILITADO, voice=audio)
    _correr(_bot().audio(update, None))
    assert not audio.descargado
    assert "muy largo" in update.effective_message.respuestas[0]


def test_audio_pesado_se_rechaza_sin_descargar(sin_agente):
    audio = Audio(60, 6 * 1024 * 1024)
    _correr(_bot().audio(_update(HABILITADO, voice=audio), None))
    assert not audio.descargado


def test_audio_cuyo_contenido_pesa_de_mas_se_rechaza_sin_transcribir(sin_agente):
    audio = Audio(60, 1000, contenido=b"x" * (6 * 1024 * 1024))
    update = _update(HABILITADO, voice=audio)
    _correr(_bot().audio(update, None))
    assert "pesa demasiado" in update.effective_message.respuestas[0]


def test_audio_valido_se_transcribe_y_va_al_agente(agente_falso, monkeypatch):
    monkeypatch.setattr(mila_bot.transcripcion, "transcribir", lambda contenido, modelo: "¿cómo viene Marta?")
    update = _update(HABILITADO, voice=Audio(15, 20_000))
    _correr(_bot().audio(update, None))
    texto, kwargs = agente_falso[0]
    assert texto == "¿cómo viene Marta?" and kwargs["origen"] == "audio"


def test_audio_sin_voz(sin_agente, monkeypatch):
    monkeypatch.setattr(mila_bot.transcripcion, "transcribir", lambda contenido, modelo: "")
    update = _update(HABILITADO, voice=Audio(5, 1000))
    _correr(_bot().audio(update, None))
    assert update.effective_message.respuestas == [mila_bot.AUDIO_VACIO]


def test_sin_proveedor_de_transcripcion_avisa(sin_agente):
    audio = Audio(10, 1000)
    update = _update(HABILITADO, voice=audio)
    _correr(_bot(transcripcion=None).audio(update, None))
    assert update.effective_message.respuestas == [mila_bot.SIN_AUDIOS]
    assert not audio.descargado


# Ráfagas, errores y logs

def test_rafaga_se_corta_antes_del_agente(agente_falso):
    bot = _bot(por_minuto=3)
    updates = [_update(HABILITADO, texto=f"pregunta {i}") for i in range(4)]
    for u in updates:
        _correr(bot.texto(u, None))
    assert len(agente_falso) == 3
    assert "minuto" in updates[-1].effective_message.respuestas[0]


def test_error_inesperado_no_muestra_detalles(monkeypatch):
    def roto(*_, **__):
        raise RuntimeError("C:\\ruta\\secreta duckdb")
    monkeypatch.setattr(mila_bot, "atender", roto)
    update = _update(HABILITADO, texto="hola, ¿cómo viene el mes?")
    _correr(_bot().texto(update, None))
    assert update.effective_message.respuestas == [mila_bot.ERROR_GENERICO]


def test_los_logs_no_guardan_el_contenido(agente_falso, caplog):
    caplog.set_level(logging.INFO, logger="mila.bot")
    _correr(_bot().texto(_update(HABILITADO, texto="¿Cómo viene Despensa Marta?"), None))
    _correr(_bot().texto(_update(DESCONOCIDO, texto="Soy otro y quiero datos"), None))
    assert caplog.records
    assert all("Marta" not in r.getMessage() and "datos" not in r.getMessage() for r in caplog.records)


def test_logs_de_httpx_silenciados_para_no_filtrar_el_token():
    mila_bot.silenciar_logs_con_token()
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING


def test_formatear_escapa_html():
    assert mila_bot.formatear("**Don Juan** <b>x</b> & y") == "<b>Don Juan</b> &lt;b&gt;x&lt;/b&gt; &amp; y"


# Configuración

@pytest.mark.parametrize("valor", ["", "abc", "123,xyz", " , "])
def test_allowlist_invalida(monkeypatch, valor):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:falso")
    monkeypatch.setenv("TELEGRAM_ALLOWLIST", valor)
    with pytest.raises(ConfigInvalida):
        config.cargar()


def test_allowlist_y_repr_sin_token(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:token-secreto")
    monkeypatch.setenv("TELEGRAM_ALLOWLIST", "111, 222")
    monkeypatch.setenv("TRANSCRIPCION_PROVEEDOR", "")
    cfg = config.cargar()
    assert cfg.allowlist == frozenset({111, 222})
    assert cfg.transcripcion_modelo is None
    assert "token-secreto" not in repr(cfg)


# Comandos: pasan por el despachador real y disparan una sola respuesta, nunca el agente

from telegram import Update as UpdateTelegram  # noqa: E402
from telegram import User  # noqa: E402

from agente import lunes as lunes_agente  # noqa: E402


@pytest.fixture
def cache_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(lunes_agente, "CACHE_DIR", tmp_path)
    return tmp_path


@pytest.fixture(autouse=True)
def telegram_sin_red(monkeypatch):
    """El initialize real del bot pide getMe a Telegram: se responde acá, sin red."""
    from telegram.ext import ExtBot

    async def get_me(self, *_, **__):
        usuario = User(id=99, is_bot=True, first_name="Mila", username="mila_comercial_bot")
        object.__setattr__(self, "_bot_user", usuario)  # lo mismo que hace el get_me real
        return usuario
    monkeypatch.setattr(ExtBot, "get_me", get_me)


def _despachar(bot, texto, con_entidad=True, usuario=HABILITADO):
    """Arma el update como lo manda Telegram y lo pasa por la Application real. Devuelve las respuestas."""
    app = bot.aplicacion()
    mensaje = {"message_id": 1, "date": 0, "chat": {"id": usuario, "type": "private"},
               "from": {"id": usuario, "is_bot": False, "first_name": "x"}, "text": texto}
    if con_entidad:
        mensaje["entities"] = [{"type": "bot_command", "offset": 0, "length": len(texto.split()[0])}]
    respuestas = []

    async def responder(update, texto_respuesta):
        respuestas.append(texto_respuesta)
    bot._responder = responder
    asyncio.run(_procesar(app, {"update_id": 1, "message": mensaje}))
    return respuestas


async def _procesar(app, datos):
    """initialize, process_update y shutdown reales (el getMe lo responde telegram_sin_red)."""
    await app.initialize()
    try:
        await app.process_update(UpdateTelegram.de_json(datos, app.bot))
    finally:
        await app.shutdown()


@pytest.mark.parametrize("con_entidad", [True, False])
def test_start_dispara_una_sola_respuesta_y_no_pasa_por_el_agente(sin_agente, sin_llm, con_entidad):
    respuestas = _despachar(_bot(), "/start", con_entidad)
    assert respuestas == [mila_bot.BIENVENIDA]


@pytest.mark.parametrize("con_entidad", [True, False])
def test_lunes_dispara_una_sola_respuesta_y_no_pasa_por_el_agente(sin_agente, sin_llm, cache_temporal, con_entidad):
    respuestas = _despachar(_bot(), "/lunes", con_entidad)
    assert len(respuestas) == 1 and respuestas[0].startswith("Esta semana te recomiendo")


def test_comando_con_nombre_del_bot(sin_agente, sin_llm):
    assert _despachar(_bot(), "/start@mila_comercial_bot") == [mila_bot.BIENVENIDA]


@pytest.mark.parametrize("con_entidad", [True, False])
def test_comando_desconocido_no_pasa_por_el_agente(sin_agente, sin_llm, con_entidad):
    assert _despachar(_bot(), "/ayuda", con_entidad) == [mila_bot.COMANDO_DESCONOCIDO]


def test_comando_de_usuario_no_habilitado(sin_agente, sin_llm):
    assert _despachar(_bot(), "/lunes", usuario=DESCONOCIDO) == []  # le contesta _habilitado, no _responder


def test_mensaje_editado_no_dispara_nada(sin_agente):
    app = _bot().aplicacion()
    editado = {"message_id": 1, "date": 0, "edit_date": 1, "chat": {"id": HABILITADO, "type": "private"},
               "from": {"id": HABILITADO, "is_bot": False, "first_name": "x"}, "text": "¿A quién visito?"}
    asyncio.run(_procesar(app, {"update_id": 1, "edited_message": editado}))


def test_lunes_devuelve_el_cacheado(sin_agente, sin_llm, cache_temporal):
    bot = _bot()
    primero = _despachar(bot, "/lunes")[0]
    ruta = cache_temporal / "lunes-2026-11-30.json"
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("Esta semana", "GUARDADO"), encoding="utf-8")
    segundo = _despachar(bot, "/lunes")[0]
    assert primero.startswith("Esta semana") and segundo.startswith("GUARDADO")


def test_despues_del_lunes_las_visitas_no_se_repiten(sin_llm, cache_temporal):
    bot = _bot()
    lista = _despachar(bot, "/lunes")[0]
    resumen = _despachar(bot, "¿A quién visito esta semana?", con_entidad=False)[0]
    assert "🔴" in lista
    assert "🔴" not in resumen and resumen.startswith("Son las mismas que te pasé")
