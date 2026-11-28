"""'¿A quién visito esta semana?' sale del mensaje del lunes cacheado y no se repite en la conversación."""

import pytest

from agente import atender, intencion, lunes
from verificaciones import MONTO, frases, menciona


@pytest.fixture(autouse=True)
def cache_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(lunes, "CACHE_DIR", tmp_path)
    return tmp_path


@pytest.mark.parametrize("mensaje", [
    "¿A quién visito esta semana?", "a quien visito", "¿A quién tengo que visitar esta semana, Mila?",
    "che, ¿qué visitas tengo?", "¿Cuáles son las visitas de esta semana?", "visitas de la semana",
    "Mila, ¿a quién debería visitar hoy?",
])
def test_detecta_el_pedido_de_visitas(mensaje):
    assert intencion.pide_visitas(mensaje)


@pytest.mark.parametrize("mensaje", [
    "¿A quién visito y cómo viene Marta?", "¿Por qué dejó de comprar Don Juan?", "¿Cómo vengo este mes?",
    "¿A quién le doy prioridad esta semana y por qué?",
])
def test_no_confunde_otras_preguntas(mensaje):
    assert not intencion.pide_visitas(mensaje)


def test_devuelve_el_mensaje_del_lunes_cacheado_sin_llamar_al_modelo(sin_llm):
    guardado = lunes.mensaje_del_lunes()["texto"]
    r = atender("¿A quién visito esta semana?")
    assert r.capa == "visitas" and r.llamadas_llm == 0 and r.tools_usadas == []
    assert r.texto == guardado


def test_si_no_hay_cache_lo_arma_y_lo_guarda(sin_llm, cache_temporal):
    r = atender("¿A quién visito esta semana?")
    assert r.texto.startswith("Esta semana te recomiendo")
    assert (cache_temporal / "lunes-2026-11-30.json").exists()


def test_si_ya_se_mando_no_repite_la_lista(sin_llm):
    primera = atender("¿A quién visito esta semana?")
    historial = [{"role": "user", "content": "¿A quién visito esta semana?"}, {"role": "assistant", "content": primera.texto}]
    segunda = atender("¿a quién visito?", historial)
    assert segunda.capa == "visitas"
    assert "🔴" not in segunda.texto and "\n" not in segunda.texto
    assert frases(segunda.texto) <= 2
    assert "Almacén Don Juan" in segunda.texto and segunda.texto.endswith("?")


@pytest.mark.llm
def test_el_agente_lista_visitas_con_el_mismo_estilo():
    r = atender("¿A quién le doy prioridad esta semana y por qué?")
    assert "visitas_de_la_semana" in r.tools_usadas
    assert "🔴" in r.texto and "más en riesgo" in r.texto.lower(), r.texto
    assert "variación" not in r.texto.lower(), r.texto


@pytest.mark.llm
def test_el_agente_no_repite_lo_que_ya_respondio():
    primera = atender("¿Cómo vengo este mes?")
    historial = [{"role": "user", "content": "¿Cómo vengo este mes?"}, {"role": "assistant", "content": primera.texto}]
    segunda = atender("¿Y cómo vengo este mes?", historial)
    assert frases(segunda.texto) <= 2, segunda.texto
    assert not MONTO.search(segunda.texto), segunda.texto  # no vuelve a tirar los números
    assert segunda.texto.rstrip().endswith("?") or menciona(segunda.texto, ["si queres", "queres", "vemos"]), segunda.texto
