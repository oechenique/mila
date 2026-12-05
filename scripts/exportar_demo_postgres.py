"""Genera n8n/sql/08_bloque3_demo_datos.sql: la demo de Mila para Postgres (Lovable Cloud).

Toma todo de lo que ya usa dbt, para que los dos motores partan de lo mismo:
  - Parámetros del pipeline: vars de dbt/dbt_project.yml.
  - Abreviaturas y rubros: seeds de dbt/seeds/.
  - Ventas crudas: bronze_ventas de data/mila.duckdb (solo ventas_ejemplo.xlsx), leída en modo
    solo lectura. Es el mismo texto que procesa silver en DuckDB.
  - Fecha de referencia: config/parametros.yml.

Antes: python scripts/generar_ejemplo.py y dbt build desde dbt/. El SQL generado no se aplica
solo: se aplica con query_database (MCP de Lovable), con aprobación del dueño del repo.
"""

import csv
from datetime import date
from pathlib import Path

import duckdb
import yaml

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "n8n" / "sql" / "08_bloque3_demo_datos.sql"
ARCHIVO_DEMO = "ventas_ejemplo.xlsx"
FILAS_POR_INSERT = 500


def texto(valor) -> str:
    """Literal de texto de SQL (standard_conforming_strings: solo se duplica la comilla)."""
    if valor is None:
        return "NULL"
    valor = str(valor)
    if "\x00" in valor:
        raise ValueError("un valor trae un carácter nulo")
    return "'" + valor.replace("'", "''") + "'"


def leer_csv(nombre: str) -> list[dict]:
    with open(RAIZ / "dbt" / "seeds" / nombre, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    print("1/4 Leyendo parámetros de dbt y config")
    vars_dbt = yaml.safe_load((RAIZ / "dbt" / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
    fecha_referencia = yaml.safe_load((RAIZ / "config" / "parametros.yml").read_text(encoding="utf-8"))["fecha_referencia"]
    if not isinstance(fecha_referencia, date):
        raise SystemExit("config/parametros.yml: fecha_referencia tiene que ser una fecha AAAA-MM-DD")

    print("2/4 Leyendo seeds")
    if leer_csv("alias_clientes.csv"):
        raise SystemExit("alias_clientes.csv tiene filas: el port a Postgres no tiene alias a mano (la web no los edita)")
    abreviaturas = leer_csv("abreviaturas.csv")
    rubros = leer_csv("rubros.csv")

    print("3/4 Leyendo bronze de data/mila.duckdb")
    con = duckdb.connect(str(RAIZ / "data" / "mila.duckdb"), read_only=True)
    try:
        filas = con.execute(
            "select _archivo_origen, _fila, fecha, cliente, producto, cantidad, monto "
            "from bronze_ventas where _archivo_origen = ? order by _fila",
            [ARCHIVO_DEMO],
        ).fetchall()
    finally:
        con.close()
    if not filas:
        raise SystemExit(f"bronze_ventas no tiene filas de {ARCHIVO_DEMO}: corré dbt build primero")

    print(f"4/4 Escribiendo {SALIDA.relative_to(RAIZ)} ({len(filas)} filas)")
    palabras = ", ".join(texto(p) for p in vars_dbt["palabras_sospechosas"])
    sql = [
        "-- Bloque 3 · Datos de la demo en Postgres. GENERADO por scripts/exportar_demo_postgres.py: no editar a mano.",
        "-- Se aplica con query_database (MCP de Lovable), con aprobación del dueño del repo.",
        "-- Reemplaza parámetros, seeds y ventas de la demo, y recalcula silver y gold con mila.calcular_gold.",
        "",
        "DELETE FROM mila.parametros_pipeline;",
        "INSERT INTO mila.parametros_pipeline (semanas_ventana, atraso_perdido, atraso_dejo_de_comprar, atraso_atrasado,",
        "  caida_volumen, suba_volumen, pedidos_recientes, pedidos_previos, largo_maximo_nombre, palabras_sospechosas)",
        f"VALUES ({int(vars_dbt['semanas_ventana'])}, {vars_dbt['atraso_perdido']}, {vars_dbt['atraso_dejo_de_comprar']}, "
        f"{vars_dbt['atraso_atrasado']}, {vars_dbt['caida_volumen']}, {vars_dbt['suba_volumen']}, "
        f"{int(vars_dbt['pedidos_recientes'])}, {int(vars_dbt['pedidos_previos'])}, "
        f"{int(vars_dbt['largo_maximo_nombre'])}, ARRAY[{palabras}]);",
        "",
        "DELETE FROM mila.abreviaturas;",
        "INSERT INTO mila.abreviaturas (abreviatura, palabra) VALUES",
        ",\n".join(f"  ({texto(a['abreviatura'])}, {texto(a['palabra'])})" for a in abreviaturas) + ";",
        "",
        "DELETE FROM mila.rubros;",
        "INSERT INTO mila.rubros (rubro) VALUES",
        ",\n".join(f"  ({texto(r['rubro'])})" for r in rubros) + ";",
        "",
        "DELETE FROM mila.ventas_crudas WHERE user_id = mila.usuario_demo();",
    ]
    for inicio in range(0, len(filas), FILAS_POR_INSERT):
        tanda = filas[inicio:inicio + FILAS_POR_INSERT]
        sql.append("INSERT INTO mila.ventas_crudas (user_id, archivo_origen, fila, fecha, cliente, producto, cantidad, monto)")
        sql.append(f"SELECT mila.usuario_demo(), {texto(ARCHIVO_DEMO)}, v.* FROM (VALUES")
        sql.append(",\n".join(
            f"({int(n)},{texto(f)},{texto(c)},{texto(p)},{texto(q)},{texto(m)})"
            for _, n, f, c, p, q, m in tanda
        ))
        sql.append(") AS v (fila, fecha, cliente, producto, cantidad, monto);")
    sql += [
        "",
        f"SELECT mila.calcular_gold(mila.usuario_demo(), DATE '{fecha_referencia.isoformat()}');",
        "",
    ]
    SALIDA.write_text("\n".join(sql), encoding="utf-8", newline="\n")
    print("Listo")


if __name__ == "__main__":
    main()
