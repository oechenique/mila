"""Los límites de mila.parametros (n8n/sql/03_bloque2_datos.sql) tienen que ser los de .env.example."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SQL_DATOS = RAIZ / "n8n" / "sql" / "03_bloque2_datos.sql"
ENV_EJEMPLO = RAIZ / ".env.example"


def _parametros_sql() -> dict[str, int]:
    texto = SQL_DATOS.read_text(encoding="utf-8")
    bloque = texto.split("INSERT INTO mila.parametros", 1)[1].split(";", 1)[0]
    return {clave: int(valor) for clave, valor in re.findall(r"\('(\w+)',\s*(\d+)\)", bloque)}


def _env_ejemplo() -> dict[str, str]:
    valores = {}
    for linea in ENV_EJEMPLO.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            clave, valor = linea.split("=", 1)
            valores[clave.strip()] = valor.strip()
    return valores


def test_hay_parametros_en_el_sql():
    assert set(_parametros_sql()) == {
        "mensaje_max_caracteres",
        "rate_limit_por_minuto",
        "rate_limit_por_dia",
    }


def test_parametros_iguales_a_env_ejemplo():
    env = _env_ejemplo()
    for clave, valor in _parametros_sql().items():
        variable = clave.upper()
        assert variable in env, f"{variable} no está en .env.example"
        assert int(env[variable]) == valor, f"{clave}: {valor} en el SQL y {env[variable]} en .env.example"
