"""El mensaje del lunes: lo arma el código, una vez por fecha de referencia, y después sale del cache."""

import pytest

from agente import lunes


@pytest.fixture
def cache_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(lunes, "CACHE_DIR", tmp_path)
    return tmp_path


def test_se_arma_una_vez_y_se_guarda(cache_temporal, sin_llm):
    primero = lunes.mensaje_del_lunes()
    segundo = lunes.mensaje_del_lunes()
    assert primero["desde_cache"] is False and segundo["desde_cache"] is True
    assert segundo["texto"] == primero["texto"]
    assert (cache_temporal / "lunes-2026-11-30.json").exists()


def test_lee_el_cache_aunque_los_datos_cambien(cache_temporal, sin_llm):
    lunes.mensaje_del_lunes()
    ruta = cache_temporal / "lunes-2026-11-30.json"
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("Esta semana", "GUARDADO"), encoding="utf-8")
    assert lunes.mensaje_del_lunes()["texto"].startswith("GUARDADO")


def test_regenerar_lo_vuelve_a_armar(cache_temporal, sin_llm):
    lunes.mensaje_del_lunes()
    ruta = cache_temporal / "lunes-2026-11-30.json"
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("Esta semana", "VIEJO"), encoding="utf-8")
    assert lunes.mensaje_del_lunes(regenerar=True)["texto"].startswith("Esta semana")


def test_tono_del_prototipo(cache_temporal, sin_llm):
    texto = lunes.mensaje_del_lunes()["texto"]
    assert texto.startswith("Esta semana te recomiendo 3 visitas:")
    assert "1. **Almacén Don Juan** 🔴" in texto
    assert "2. **Autoservicio Los Hermanos** 🟠" in texto
    assert "3. **Kiosco La Esquina** 🟡" in texto
    assert texto.count("Es tu cliente más en riesgo.") == 1
    assert "Pasá vos, no el preventista." in texto and "Un llamado alcanza." in texto
    assert "Y una buena: **Despensa Marta** te está comprando 29% más." in texto
    assert "Autoservicio El Trébol" in texto  # perdido, aparte
    plano = texto.lower()
    assert "variación" not in plano and "frecuencia habitual" not in plano
    assert not any(p in plano for p in ["armemos", "armar un mensaje", "te armo", "mandar un mensaje", "agend"])
