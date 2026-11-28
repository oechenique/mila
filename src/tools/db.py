"""Único punto de acceso a DuckDB para las tools.

- Conexión read-only, sin acceso externo (no puede leer archivos ni ir a la red) y con la
  configuración bloqueada para que ninguna consulta la cambie.
- Las consultas están fijas acá, por nombre: una tool elige cuál correr y le pasa parámetros,
  nunca SQL. Todas leen solo tablas gold (lo verifica tests/tools/test_db.py).
- Cualquier error de la base se convierte en un ErrorConsulta genérico: el detalle no sale.
- Los logs guardan metadatos (consulta, filas, tiempo, tipo de error), nunca parámetros.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any

import duckdb

from .errores import ErrorConsulta

RAIZ = Path(__file__).resolve().parents[2]
RUTA_POR_DEFECTO = RAIZ / "data" / "mila.duckdb"
TABLAS_GOLD = frozenset({"metricas_cliente", "visitas_semana", "clientes_perdidos", "resumen_mes", "precios_producto"})
MAX_FILAS = 50

log = logging.getLogger("mila.tools")

_VISITA = """
    prioridad, cliente, motivo, ultima_compra, dias_sin_comprar, frecuencia_habitual_dias,
    variacion_volumen, ultimos_pedidos_en_baja, productos_dejados
"""

_MES = """
    mes, monto_total, pedidos, clientes_activos, ticket_promedio, dias_con_datos, mes_completo,
    variacion_monto_mes_anterior, monto_mes_anterior_mismo_periodo, variacion_mismo_periodo
"""

CONSULTAS: dict[str, str] = {
    "fecha_referencia": "select max(fecha_referencia) as fecha_referencia from metricas_cliente",
    "visitas": f"""
        select {_VISITA} from visitas_semana
        where not es_buena_noticia
        order by prioridad
        limit ?
    """,
    "buena_noticia": f"""
        select {_VISITA} from visitas_semana
        where es_buena_noticia
        order by prioridad
        limit 1
    """,
    "buscar_cliente": """
        select cliente, strip_accents(lower(cliente)) = strip_accents(lower(?)) as exacto
        from metricas_cliente
        where contains(strip_accents(lower(cliente)), strip_accents(lower(?)))
        order by exacto desc, cliente
        limit ?
    """,
    "detalle_cliente": """
        select
            m.cliente, m.primera_compra, m.ultima_compra, m.pedidos, m.frecuencia_habitual_dias,
            m.dias_sin_comprar, m.atraso, m.pedidos_ventana_actual, m.pedidos_ventana_previa,
            m.volumen_por_pedido_actual, m.volumen_por_pedido_previo, m.variacion_volumen,
            m.ultimos_pedidos_en_baja, m.productos_dejados,
            v.prioridad as prioridad_visita, v.motivo as motivo_visita,
            p.cliente_id is not null as perdido
        from metricas_cliente as m
        left join visitas_semana as v on v.cliente_id = m.cliente_id
        left join clientes_perdidos as p on p.cliente_id = m.cliente_id
        where m.cliente = ?
    """,
    "periodo_ventas": "select min(mes) as desde, max(mes) as hasta, count(*) as meses from resumen_mes",
    "mes_actual": f"select {_MES} from resumen_mes where es_mes_actual",
    "mes_anterior": f"""
        select {_MES} from resumen_mes
        where mes = (select (mes - interval 1 month)::date from resumen_mes where es_mes_actual)
    """,
    "buscar_producto": """
        select distinct producto, strip_accents(lower(producto)) = strip_accents(lower(?)) as exacto
        from precios_producto
        where contains(strip_accents(lower(producto)), strip_accents(lower(?)))
        order by exacto desc, producto
        limit ?
    """,
    "precios_producto": """
        select mes, precio_promedio, precio_minimo, precio_maximo, cantidad_total, variacion_precio_mes_anterior
        from precios_producto
        where producto = ?
        order by mes
        limit 24
    """,
    "perdidos_total": "select count(*) as total from clientes_perdidos",
    "perdidos": """
        select cliente, ultima_compra, dias_sin_comprar, frecuencia_habitual_dias, pedidos
        from clientes_perdidos
        order by orden
        limit ?
    """,
}


def ruta_base() -> Path:
    """MILA_DUCKDB si está definida (relativa a la raíz del repo), si no data/mila.duckdb."""
    valor = os.environ.get("MILA_DUCKDB")
    if not valor:
        return RUTA_POR_DEFECTO
    ruta = Path(valor)
    return ruta if ruta.is_absolute() else RAIZ / ruta


def conectar() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(
        str(ruta_base()),
        read_only=True,
        config={"enable_external_access": False, "lock_configuration": True},
    )


def consultar(nombre: str, parametros: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Corre una consulta fija por nombre y devuelve las filas como dicts."""
    sql = CONSULTAS.get(nombre)
    if sql is None:
        log.error("consulta=%s error=desconocida", nombre)
        raise ErrorConsulta()

    inicio = time.perf_counter()
    try:
        with conectar() as con:
            cursor = con.execute(sql, list(parametros))
            columnas = [d[0] for d in cursor.description]
            filas = cursor.fetchmany(MAX_FILAS + 1)
    except duckdb.Error as exc:
        log.warning("consulta=%s error=%s", nombre, type(exc).__name__)
        raise ErrorConsulta() from None

    if len(filas) > MAX_FILAS:
        log.warning("consulta=%s error=demasiadas_filas", nombre)
        raise ErrorConsulta()

    log.info("consulta=%s filas=%d ms=%d", nombre, len(filas), (time.perf_counter() - inicio) * 1000)
    return [dict(zip(columnas, fila)) for fila in filas]
