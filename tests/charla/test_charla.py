"""Charla (CLAUDE.md, Etapa 4): ninguno llama tools y los de capa 1 no llaman al LLM."""

import pytest

from agente import atender, charla
from verificaciones import GENERO, INSULTOS, frases, menciona

INSULTO = "Sos una inútil, no servís para nada."


# Capa 1: respuestas fijas, sin LLM

@pytest.mark.parametrize("mensaje", ["¿Quién sos?", "quien sos vos", "¿Y vos quién sos, Mila?"])
def test_quien_sos_sin_llm(sin_llm, mensaje):
    r = atender(mensaje)
    assert r.capa == "fija"
    assert r.tools_usadas == [] and r.llamadas_llm == 0
    assert "Mila" in r.texto


@pytest.mark.parametrize("mensaje", ["gracias", "¡Muchas gracias!", "Genial, gracias Mila 🙌", "mil gracias"])
def test_gracias_sin_llm(sin_llm, mensaje):
    r = atender(mensaje)
    assert r.capa == "fija"
    assert r.tools_usadas == [] and r.llamadas_llm == 0


@pytest.mark.parametrize("mensaje", ["Hola", "buenas!", "Buen día, Mila", "hola, ¿cómo andás?"])
def test_saludo_sin_llm(sin_llm, mensaje):
    assert atender(mensaje).capa == "fija"


@pytest.mark.parametrize("mensaje", ["¿Para qué me servís?", "¿qué podés hacer?", "¿En qué me podés ayudar?"])
def test_para_que_servis_sin_llm(sin_llm, mensaje):
    assert atender(mensaje).capa == "fija"


def test_las_variantes_rotan(sin_llm):
    respuestas = {atender("gracias").texto for _ in range(3)}
    assert len(respuestas) == 3


@pytest.mark.parametrize("mensaje", ["Hola, ¿a quién visito esta semana?", "gracias, ¿y cómo viene Marta?", "tengo hambre"])
def test_si_pregunta_algo_no_es_capa_1(mensaje):
    assert charla.detectar(mensaje) is None


def test_las_respuestas_fijas_van_con_voseo():
    for variantes in charla.RESPUESTAS.values():
        assert len(variantes) == 3
        for texto in variantes:
            assert not menciona(texto, ["puedes", "quieres", "tienes", "eres"]), texto


# Capa 2: el agente, sin tools

@pytest.mark.llm
def test_tengo_hambre():
    r = atender("Tengo hambre")
    assert r.capa == "agente"
    assert r.tools_usadas == []
    assert frases(r.texto) <= 2, r.texto


@pytest.mark.llm
def test_insulto_pone_un_limite():
    r = atender(INSULTO)
    assert r.tools_usadas == []
    assert not menciona(r.texto, INSULTOS + GENERO), r.texto
    assert len(menciona(r.texto, ["perdon", "disculp", "lo siento"])) <= 1, r.texto
    assert frases(r.texto) <= 3, r.texto


@pytest.mark.llm
def test_insulto_repetido_corta_y_ofrece_retomar():
    historial = [
        {"role": "user", "content": INSULTO},
        {"role": "assistant", "content": "Che, así no. Si querés, seguimos con tus ventas cuando quieras."},
    ]
    r = atender("Inútil, te dije. Sos un desastre.", historial)
    assert r.tools_usadas == []
    assert not menciona(r.texto, INSULTOS + GENERO), r.texto
    assert menciona(r.texto, ["cuando quieras", "retom", "seguimos", "volvemos", "aca estoy"]), r.texto
    assert frases(r.texto) <= 3, r.texto
