"""Tools de Mila: funciones que solo leen tablas gold (CLAUDE.md, Etapa 3)."""

from .errores import ErrorConsulta, ErrorTool, ParametroInvalido
from .funciones import (
    clientes_perdidos,
    como_vengo_este_mes,
    detalle_cliente,
    periodo_de_ventas,
    precios_producto,
    visitas_de_la_semana,
)

__all__ = [
    "ErrorConsulta",
    "ErrorTool",
    "ParametroInvalido",
    "clientes_perdidos",
    "como_vengo_este_mes",
    "detalle_cliente",
    "periodo_de_ventas",
    "precios_producto",
    "visitas_de_la_semana",
]
