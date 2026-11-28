"""Las tools de Mila. Solo leen tablas gold y devuelven datos agregados, listos para contar.

Cada función valida sus parámetros, no calcula nada nuevo (las cuentas las hizo el pipeline) y
devuelve un dict serializable a JSON. Si un dato no está, lo dice con None o una lista vacía:
nunca completa con un valor plausible. Los porcentajes ya vienen redondeados para no hacer
cuentas en el agente.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from . import validacion
from .db import consultar

VISITAS_POR_SEMANA = 3
MAX_COINCIDENCIAS = 5
MAX_PERDIDOS = 10


def _valor(v: Any) -> Any:
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    return v


def _pct(v: float | None) -> int | None:
    return None if v is None else round(v * 100)


def _lista(v: str | None) -> list[str]:
    return v.split(", ") if v else []


def _visita(f: dict) -> dict:
    return {
        "prioridad": f["prioridad"],
        "cliente": f["cliente"],
        "motivo": f["motivo"],
        "ultima_compra": _valor(f["ultima_compra"]),
        "dias_sin_comprar": f["dias_sin_comprar"],
        "compra_cada_dias": f["frecuencia_habitual_dias"],
        "variacion_volumen_pct": _pct(f["variacion_volumen"]),
        "ultimos_pedidos_en_baja": f["ultimos_pedidos_en_baja"],
        "productos_que_dejo": _lista(f["productos_dejados"]),
    }


def _mes(f: dict | None) -> dict | None:
    if f is None:
        return None
    return {
        "mes": f["mes"].strftime("%Y-%m"),
        "monto_total": _valor(f["monto_total"]),
        "pedidos": f["pedidos"],
        "clientes_activos": f["clientes_activos"],
        "ticket_promedio": _valor(f["ticket_promedio"]),
        "dias_con_datos": f["dias_con_datos"],
        "mes_completo": f["mes_completo"],
        "variacion_vs_mes_anterior_pct": _pct(f["variacion_monto_mes_anterior"]),
        "monto_mes_anterior_mismos_dias": _valor(f["monto_mes_anterior_mismo_periodo"]),
        "variacion_vs_mismos_dias_mes_anterior_pct": _pct(f["variacion_mismo_periodo"]),
    }


def _fecha_referencia() -> str | None:
    filas = consultar("fecha_referencia")
    return _valor(filas[0]["fecha_referencia"]) if filas else None


def _resolver(consulta: str, buscado: str, campo: str) -> tuple[str | None, list[str]]:
    """Busca por nombre parcial, sin mayúsculas ni acentos. Devuelve (elegido, coincidencias)."""
    filas = consultar(consulta, (buscado, buscado, MAX_COINCIDENCIAS))
    if filas and (filas[0]["exacto"] or len(filas) == 1):
        return filas[0][campo], []
    return None, [f[campo] for f in filas]


def visitas_de_la_semana(**extra: Any) -> dict:
    """Las 3 visitas más urgentes de la semana y la buena noticia (el mejor cliente en crecimiento)."""
    validacion.sin_parametros(extra)
    buena = consultar("buena_noticia")
    return {
        "fecha_referencia": _fecha_referencia(),
        "visitas": [_visita(f) for f in consultar("visitas", (VISITAS_POR_SEMANA,))],
        "buena_noticia": _visita(buena[0]) if buena else None,
    }


def detalle_cliente(nombre: Any) -> dict:
    """Cómo viene un cliente. Si el nombre es ambiguo o no está, devuelve las coincidencias."""
    buscado = validacion.texto(nombre, "nombre del cliente")
    elegido, coincidencias = _resolver("buscar_cliente", buscado, "cliente")
    if elegido is None:
        return {"encontrado": False, "coincidencias": coincidencias, "cliente": None}

    f = consultar("detalle_cliente", (elegido,))[0]
    return {
        "encontrado": True,
        "coincidencias": [],
        "cliente": {
            "nombre": f["cliente"],
            "primera_compra": _valor(f["primera_compra"]),
            "ultima_compra": _valor(f["ultima_compra"]),
            "pedidos": f["pedidos"],
            "compra_cada_dias": f["frecuencia_habitual_dias"],
            "dias_sin_comprar": f["dias_sin_comprar"],
            "veces_su_frecuencia_sin_comprar": f["atraso"],
            "pedidos_ultimas_8_semanas": f["pedidos_ventana_actual"],
            "pedidos_8_semanas_previas": f["pedidos_ventana_previa"],
            "cantidad_por_pedido_ultimas_8_semanas": _valor(f["volumen_por_pedido_actual"]),
            "cantidad_por_pedido_8_semanas_previas": _valor(f["volumen_por_pedido_previo"]),
            "variacion_volumen_pct": _pct(f["variacion_volumen"]),
            "ultimos_pedidos_en_baja": f["ultimos_pedidos_en_baja"],
            "productos_que_dejo": _lista(f["productos_dejados"]),
            "motivo_de_visita": f["motivo_visita"],
            "prioridad_de_visita": f["prioridad_visita"],
            "perdido": f["perdido"],
        },
    }


def como_vengo_este_mes(**extra: Any) -> dict:
    """El mes en curso contra el anterior, en monto, pedidos y clientes, y desde cuándo hay ventas."""
    validacion.sin_parametros(extra)
    actual = consultar("mes_actual")
    anterior = consultar("mes_anterior")
    return {
        **periodo_de_ventas(),
        "mes_actual": _mes(actual[0] if actual else None),
        "mes_anterior": _mes(anterior[0] if anterior else None),
    }


def precios_producto(producto: Any) -> dict:
    """Precio promedio por mes de un producto. Si es ambiguo o no está, devuelve las coincidencias."""
    buscado = validacion.texto(producto, "producto")
    elegido, coincidencias = _resolver("buscar_producto", buscado, "producto")
    if elegido is None:
        return {"encontrado": False, "coincidencias": coincidencias, "producto": None, "meses": []}

    meses = [
        {
            "mes": f["mes"].strftime("%Y-%m"),
            "precio_promedio": _valor(f["precio_promedio"]),
            "precio_minimo": _valor(f["precio_minimo"]),
            "precio_maximo": _valor(f["precio_maximo"]),
            "cantidad_vendida": _valor(f["cantidad_total"]),
            "variacion_vs_mes_anterior_pct": _pct(f["variacion_precio_mes_anterior"]),
        }
        for f in consultar("precios_producto", (elegido,))
    ]
    return {"encontrado": True, "coincidencias": [], "producto": elegido, "meses": meses}


def periodo_de_ventas(**extra: Any) -> dict:
    """Desde y hasta qué mes hay ventas cargadas. No es una tool del modelo: el agente lo suma al contexto."""
    validacion.sin_parametros(extra)
    periodo = consultar("periodo_ventas")[0]
    return {
        "fecha_referencia": _fecha_referencia(),
        "ventas_desde": periodo["desde"].strftime("%Y-%m") if periodo["desde"] else None,
        "ventas_hasta": periodo["hasta"].strftime("%Y-%m") if periodo["hasta"] else None,
        "meses_con_ventas": periodo["meses"],
    }


def clientes_perdidos(**extra: Any) -> dict:
    """Clientes que dejaron de comprar hace mucho (más de 6 veces su frecuencia). Se mencionan aparte."""
    validacion.sin_parametros(extra)
    return {
        "fecha_referencia": _fecha_referencia(),
        "total": consultar("perdidos_total")[0]["total"],
        "clientes": [
            {
                "cliente": f["cliente"],
                "ultima_compra": _valor(f["ultima_compra"]),
                "dias_sin_comprar": f["dias_sin_comprar"],
                "compraba_cada_dias": f["frecuencia_habitual_dias"],
                "pedidos": f["pedidos"],
            }
            for f in consultar("perdidos", (MAX_PERDIDOS,))
        ],
    }
