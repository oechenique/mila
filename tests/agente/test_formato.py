"""El bloque de visitas armado por código: emojis, cliente más en riesgo e indicación concreta."""

import pytest

from agente import formato


def _visita(motivo, **datos):
    base = {"prioridad": 1, "cliente": "Cliente X", "motivo": motivo, "ultima_compra": "2026-11-01",
            "dias_sin_comprar": 10, "compra_cada_dias": 7.0, "variacion_volumen_pct": None,
            "ultimos_pedidos_en_baja": False, "productos_que_dejo": []}
    return {**base, **datos}


@pytest.mark.parametrize("dias, esperado", [(1, "1 día"), (9, "9 días"), (22, "3 semanas"), (35, "5 semanas"), (100, "3 meses")])
def test_hace(dias, esperado):
    assert formato.hace(dias) == esperado


@pytest.mark.parametrize("frecuencia, esperado", [(7.0, "todas las semanas"), (14.0, "cada dos semanas"),
                                                  (30.0, "una vez por mes"), (10.0, "cada 10 días"), (None, "seguido")])
def test_cada(frecuencia, esperado):
    assert formato.cada(frecuencia) == esperado


@pytest.mark.parametrize("motivo, emoji, indicacion", [
    ("Dejó de comprar", "🔴", "Pasá vos, no el preventista."),
    ("Viene atrasado", "🟠", "Un llamado alcanza."),
    ("Dejó de llevar productos", "🟡", "Preguntale si se lo está comprando a otro."),
    ("Bajó el volumen", "🟡", "Pasá a ver qué cambió."),
])
def test_cada_motivo_tiene_emoji_e_indicacion(motivo, emoji, indicacion):
    linea = formato.linea_visita(_visita(motivo, variacion_volumen_pct=-30, productos_que_dejo=["Yerba 1kg"]), 2, False)
    assert linea.startswith(f"2. **Cliente X** {emoji}")
    assert linea.endswith(indicacion)
    assert "más en riesgo" not in linea


def test_solo_el_primero_es_el_mas_en_riesgo():
    visitas = {"visitas": [_visita("Dejó de comprar"), _visita("Viene atrasado", cliente="Otro")], "buena_noticia": None}
    lineas = formato.lineas_visitas(visitas)
    assert "Es tu cliente más en riesgo." in lineas[0] and "más en riesgo" not in lineas[1]


def test_sin_lenguaje_de_tablero():
    visitas = {"visitas": [_visita("Bajó el volumen", variacion_volumen_pct=-40)],
               "buena_noticia": _visita("Viene creciendo", variacion_volumen_pct=29)}
    texto = formato.mensaje_visitas(visitas).lower()
    assert "40% menos que antes" in texto and "te está comprando 29% más" in texto
    for palabra in ["variación", "volumen", "frecuencia", "prioridad"]:
        assert palabra not in texto


def test_sin_visitas():
    texto = formato.mensaje_visitas({"visitas": [], "buena_noticia": None})
    assert texto.startswith("Esta semana no hay visitas urgentes")


def test_resumen_repetido_es_una_frase_con_el_paso_siguiente():
    visitas = {"visitas": [_visita("Dejó de comprar", cliente="A"), _visita("Viene atrasado", cliente="B")], "buena_noticia": None}
    texto = formato.resumen_repetido(visitas)
    assert texto == "Son las mismas que te pasé: A y B. ¿Querés que veamos en detalle cómo viene A?"
