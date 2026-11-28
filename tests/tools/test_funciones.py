"""Qué devuelve cada tool con los datos de ejemplo."""

import json

import pytest

import tools


@pytest.mark.parametrize(
    "tool, args",
    [
        (tools.visitas_de_la_semana, {}),
        (tools.detalle_cliente, {"nombre": "Don Juan"}),
        (tools.como_vengo_este_mes, {}),
        (tools.precios_producto, {"producto": "Yerba"}),
        (tools.clientes_perdidos, {}),
    ],
)
def test_resultado_serializable(tool, args):
    json.dumps(tool(**args), ensure_ascii=False)


def test_visitas_tres_mas_buena_noticia():
    r = tools.visitas_de_la_semana()
    assert r["fecha_referencia"] == "2026-11-30"
    assert [v["cliente"] for v in r["visitas"]] == ["Almacén Don Juan", "Autoservicio Los Hermanos", "Kiosco La Esquina"]
    assert [v["prioridad"] for v in r["visitas"]] == [1, 2, 3]
    assert r["buena_noticia"]["cliente"] == "Despensa Marta"
    assert r["buena_noticia"]["motivo"] == "Viene creciendo"
    assert r["buena_noticia"]["variacion_volumen_pct"] == 29


def test_visitas_datos_de_don_juan():
    don_juan = tools.visitas_de_la_semana()["visitas"][0]
    assert don_juan["motivo"] == "Dejó de comprar"
    assert don_juan["dias_sin_comprar"] == 35
    assert don_juan["compra_cada_dias"] == 7
    assert don_juan["ultimos_pedidos_en_baja"] is True
    assert don_juan["productos_que_dejo"] == ["Leche entera 1L", "Yogur bebible 1L"]


def test_detalle_cliente_sin_acentos_ni_mayusculas():
    r = tools.detalle_cliente("almacen don juan")
    assert r["encontrado"] is True
    assert r["cliente"]["nombre"] == "Almacén Don Juan"
    assert r["cliente"]["motivo_de_visita"] == "Dejó de comprar"
    assert r["cliente"]["perdido"] is False


def test_detalle_cliente_por_nombre_parcial():
    assert tools.detalle_cliente("Marta")["cliente"]["nombre"] == "Despensa Marta"


def test_detalle_cliente_perdido():
    r = tools.detalle_cliente("El Trébol")
    assert r["cliente"]["perdido"] is True
    assert r["cliente"]["motivo_de_visita"] is None


def test_detalle_cliente_ambiguo_devuelve_coincidencias():
    r = tools.detalle_cliente("Kiosco")
    assert r["encontrado"] is False
    assert r["cliente"] is None
    assert r["coincidencias"] == ["Kiosco Avenida", "Kiosco El Paso", "Kiosco La Esquina"]


def test_detalle_cliente_inexistente_no_inventa():
    assert tools.detalle_cliente("Supermercado Inventado") == {"encontrado": False, "coincidencias": [], "cliente": None}


def test_como_vengo_este_mes():
    r = tools.como_vengo_este_mes()
    assert r["mes_actual"]["mes"] == "2026-11"
    assert r["mes_actual"]["dias_con_datos"] == 29
    assert r["mes_actual"]["mes_completo"] is False
    assert r["mes_anterior"]["mes"] == "2026-10"
    assert (r["ventas_desde"], r["ventas_hasta"], r["meses_con_ventas"]) == ("2026-06", "2026-11", 6)
    assert isinstance(r["mes_actual"]["variacion_vs_mismos_dias_mes_anterior_pct"], int)


def test_precios_producto():
    r = tools.precios_producto("yerba")
    assert r["producto"] == "Yerba 1kg"
    assert [m["mes"] for m in r["meses"]] == ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
    assert r["meses"][0]["precio_promedio"] == 4200
    assert r["meses"][1]["variacion_vs_mes_anterior_pct"] == 3


def test_precios_producto_ambiguo():
    r = tools.precios_producto("Gaseosa")
    assert r["encontrado"] is False
    assert r["coincidencias"] == ["Gaseosa cola 2,25L", "Gaseosa cola 500ml"]


def test_precios_producto_inexistente():
    assert tools.precios_producto("Fernet")["meses"] == []


def test_clientes_perdidos():
    r = tools.clientes_perdidos()
    assert r["total"] == 1
    assert r["clientes"][0]["cliente"] == "Autoservicio El Trébol"
    assert r["clientes"][0]["dias_sin_comprar"] == 100


def test_cliente_perdido_no_esta_en_visitas():
    visitas = tools.visitas_de_la_semana()
    nombres = [v["cliente"] for v in visitas["visitas"]] + [visitas["buena_noticia"]["cliente"]]
    assert "Autoservicio El Trébol" not in nombres
