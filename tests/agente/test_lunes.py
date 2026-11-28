"""El mensaje del lunes se genera una vez por fecha de referencia y después sale del cache."""

import pytest

from agente import lunes, openrouter


@pytest.fixture
def cache_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(lunes, "CACHE_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def modelo_contado(monkeypatch):
    pedidos = []

    def completar(**kwargs):
        pedidos.append(kwargs)
        return {"choices": [{"message": {"content": f"¡Buen lunes! Versión {len(pedidos)}."}}], "usage": {}}
    monkeypatch.setattr(openrouter, "completar", completar)
    return pedidos


def test_se_genera_una_vez_y_se_guarda(cache_temporal, modelo_contado):
    primero = lunes.mensaje_del_lunes()
    segundo = lunes.mensaje_del_lunes()
    assert len(modelo_contado) == 1
    assert primero["desde_cache"] is False and segundo["desde_cache"] is True
    assert segundo["texto"] == primero["texto"] == "¡Buen lunes! Versión 1."
    assert (cache_temporal / "lunes-2026-11-30.json").exists()


def test_regenerar_vuelve_a_llamar_al_modelo(cache_temporal, modelo_contado):
    lunes.mensaje_del_lunes()
    assert lunes.mensaje_del_lunes(regenerar=True)["texto"] == "¡Buen lunes! Versión 2."
    assert lunes.mensaje_del_lunes()["texto"] == "¡Buen lunes! Versión 2."


def test_los_datos_van_delimitados_sin_que_el_modelo_elija_tools(cache_temporal, modelo_contado):
    lunes.mensaje_del_lunes()
    pedido = modelo_contado[0]
    assert pedido["tool_choice"] == "none"
    contenido = pedido["mensajes"][-1]["content"]
    assert '<datos_de_tool nombre="visitas_de_la_semana">' in contenido
    assert '<datos_de_tool nombre="clientes_perdidos">' in contenido
    assert "Almacén Don Juan" in contenido


def test_si_el_modelo_no_responde_no_se_guarda_nada(cache_temporal, monkeypatch):
    monkeypatch.setattr(openrouter, "completar", lambda **_: {"choices": [{"message": {"content": ""}}]})
    with pytest.raises(openrouter.ErrorLLM):
        lunes.mensaje_del_lunes()
    assert not list(cache_temporal.iterdir())
