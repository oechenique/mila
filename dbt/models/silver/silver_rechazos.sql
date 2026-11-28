-- Filas que no entran al análisis, con los valores tal como vinieron y el motivo.
select
    _archivo_origen,
    _fila,
    fecha_cruda as fecha,
    cliente_crudo as cliente,
    producto_crudo as producto,
    cantidad_cruda as cantidad,
    monto_crudo as monto,
    motivo,
    _fecha_ingesta
from {{ ref('silver_ventas_tipadas') }}
where motivo is not null
