"""Los tests de las tools corren contra la base que deja el pipeline con los datos de ejemplo
(fecha de referencia 30/11/2026). Antes: scripts/generar_ejemplo.py y dbt build."""

import pytest

from tools import db


@pytest.fixture(autouse=True, scope="session")
def base_del_pipeline():
    if not db.ruta_base().exists():
        pytest.fail("Falta la base del pipeline: corré `dbt build --profiles-dir .` desde dbt/.")
