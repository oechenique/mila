"""Bronze: carga cruda de los archivos del landing, sin tipar.

Lee cada .xlsx y .csv de data/landing/, renombra las columnas según
config/mapeo_columnas.yml y guarda todo como texto, con archivo de origen,
fila y fecha de ingesta. Las fórmulas no se evalúan: se lee el valor guardado.
Cualquier otra extensión (por ejemplo .xlsm) se ignora.
"""

from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

COLUMNAS = ["fecha", "cliente", "producto", "cantidad", "monto"]
EXTENSIONES = {".xlsx", ".csv"}


def _texto(valor):
    """Valor de una celda a texto, sin interpretarlo."""
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return None
    if isinstance(valor, (datetime, pd.Timestamp)):
        return valor.strftime("%Y-%m-%d") if valor.time() == datetime.min.time() else valor.isoformat(sep=" ")
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def _leer(archivo: Path) -> pd.DataFrame:
    if archivo.suffix.lower() == ".csv":
        return pd.read_csv(archivo, dtype=str, keep_default_na=False)
    return pd.read_excel(archivo, sheet_name=0, dtype=object, engine="openpyxl")


def model(dbt, session):
    landing = Path(dbt.config.get("landing_dir"))
    mapeo = yaml.safe_load(Path(dbt.config.get("mapeo_columnas")).read_text(encoding="utf-8"))
    ingesta = datetime.now(timezone.utc).replace(tzinfo=None)

    partes = []
    for archivo in sorted(p for p in landing.iterdir() if p.suffix.lower() in EXTENSIONES):
        crudo = _leer(archivo)
        faltan = [mapeo[c] for c in COLUMNAS if mapeo[c] not in crudo.columns]
        if faltan:
            raise ValueError(f"{archivo.name}: faltan las columnas {', '.join(faltan)} (revisá config/mapeo_columnas.yml)")
        parte = pd.DataFrame({c: [_texto(v) for v in crudo[mapeo[c]]] for c in COLUMNAS})
        parte["_archivo_origen"] = archivo.name
        parte["_fila"] = range(2, len(parte) + 2)  # fila del archivo: la 1 es el encabezado
        parte["_fecha_ingesta"] = ingesta
        partes.append(parte)

    if not partes:
        partes = [pd.DataFrame({c: [] for c in [*COLUMNAS, "_archivo_origen", "_fila", "_fecha_ingesta"]})]
    df = pd.concat(partes, ignore_index=True)
    for c in [*COLUMNAS, "_archivo_origen"]:
        df[c] = df[c].astype("string")
    df["_fila"] = df["_fila"].astype("int64")
    df["_fecha_ingesta"] = pd.to_datetime(df["_fecha_ingesta"])
    return df
