"""Mínimo privilegio y errores genéricos del acceso a datos."""

import re

import duckdb
import pytest

import tools
from tools import ErrorConsulta, db


def test_las_consultas_solo_leen_tablas_gold():
    for nombre, sql in db.CONSULTAS.items():
        tablas = set(re.findall(r"\b(?:from|join)\s+([a-z_][a-z0-9_]*)", sql, flags=re.IGNORECASE))
        assert tablas, nombre
        assert tablas <= db.TABLAS_GOLD, f"{nombre} lee {tablas - db.TABLAS_GOLD}"


def test_las_consultas_no_modifican_nada():
    for nombre, sql in db.CONSULTAS.items():
        assert sql.strip().lower().startswith("select"), nombre


def test_conexion_read_only():
    with db.conectar() as con, pytest.raises(duckdb.Error):
        con.execute("create table intruso (x integer)")


def test_conexion_sin_acceso_externo():
    with db.conectar() as con, pytest.raises(duckdb.Error):
        con.execute("select * from read_csv('pyproject.toml')")


def test_configuracion_bloqueada():
    with db.conectar() as con, pytest.raises(duckdb.Error):
        con.execute("set enable_external_access = true")


def test_consulta_desconocida():
    with pytest.raises(ErrorConsulta):
        db.consultar("select * from silver_ventas")


def test_error_de_la_base_es_generico(monkeypatch, tmp_path):
    ruta = tmp_path / "no_existe" / "mila.duckdb"
    monkeypatch.setenv("MILA_DUCKDB", str(ruta))
    with pytest.raises(ErrorConsulta) as exc:
        tools.visitas_de_la_semana()
    mensaje = str(exc.value)
    assert mensaje == ErrorConsulta.mensaje
    assert "duckdb" not in mensaje.lower() and str(tmp_path) not in mensaje
    assert exc.value.__cause__ is None and exc.value.__suppress_context__


def test_los_logs_no_guardan_parametros(caplog):
    caplog.set_level("INFO", logger="mila.tools")
    tools.detalle_cliente("Despensa Marta")
    assert caplog.records
    assert all("Marta" not in r.getMessage() for r in caplog.records)
