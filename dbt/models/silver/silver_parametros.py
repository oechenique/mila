"""Parámetros del negocio leídos de config/parametros.yml (una sola fila).

La fecha de referencia es contra la que se calculan los "días sin comprar".
"""

from datetime import date
from pathlib import Path

import yaml


def model(dbt, session):
    parametros = yaml.safe_load(Path(dbt.config.get("parametros")).read_text(encoding="utf-8"))
    fecha = parametros.get("fecha_referencia")
    if not isinstance(fecha, date):
        raise ValueError("config/parametros.yml: fecha_referencia tiene que ser una fecha AAAA-MM-DD")
    return session.sql(f"select date '{fecha.isoformat()}' as fecha_referencia")
