"""Conversación: referencias por contexto y criterio general del rubro (llaman al modelo real)."""

import re

import pytest

from agente import atender
from verificaciones import MONTO, menciona, montos_inventados

HISTORIAL_DON_JUAN = [
    {"role": "user", "content": "¿Y Juan por qué dejó de comprar?"},
    {"role": "assistant", "content": (
        "El motivo exacto no aparece en tus ventas. Almacén Don Juan lleva 35 días sin comprar; te compraba "
        "todas las semanas. Antes de cortar dejó de llevar leche entera 1L y yogur bebible 1L. Yo lo visitaría "
        "para preguntarle qué pasó."
    )},
]


@pytest.mark.llm
def test_resuelve_el_pronombre_con_el_historial_y_responde_las_dos_partes():
    r = atender("¿Subieron mis precios o él dejó de comprar de a poco?", HISTORIAL_DON_JUAN)
    assert "precios_producto" in r.tools_usadas, r.tools_usadas
    assert not menciona(r.texto, ["a quien te referis", "de que cliente", "cual cliente"]), r.texto
    consultados = {d["datos"]["producto"] for d in r.datos_tools if not d["es_error"] and "meses" in d.get("datos", {})}
    assert consultados & {"Leche entera 1L", "Yogur bebible 1L"}, consultados  # revisó lo que Don Juan dejó
    assert menciona(r.texto, ["precio", "subi", "aument"]), r.texto  # primera parte: precios
    assert menciona(r.texto, ["de a poco", "pedido", "menos", "baj", "35", "semanas"]), r.texto  # segunda parte
    assert not montos_inventados(r.texto, r.datos_tools), r.texto


@pytest.mark.llm
def test_criterio_del_rubro_sin_numeros_y_aclarado():
    r = atender("¿Meto artículos de Navidad ya?")
    assert menciona(r.texto, ["bebida", "sidra", "turron"]), r.texto
    assert menciona(r.texto, ["general", "en el rubro", "suele", "por lo general"]), r.texto
    assert menciona(r.texto, ["diciembre"]) and menciona(r.texto, ["no hay", "no tengo", "no tenes", "no esta", "no aparece"]), r.texto
    assert not MONTO.search(r.texto) and not re.search(r"\d+\s?%", r.texto), r.texto  # sin números del rubro
