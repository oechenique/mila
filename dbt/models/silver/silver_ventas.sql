-- Ventas válidas, sin duplicados ni nombres en revisión, con el cliente unificado.
select
    t.fecha,
    v.cliente_id,
    c.nombre as cliente,
    t.producto,
    t.cantidad,
    t.monto,
    t._archivo_origen,
    t._fila
from {{ ref('silver_ventas_tipadas') }} as t
join {{ ref('silver_clientes_variantes') }} as v on v.variante = t.cliente
join {{ ref('silver_clientes') }} as c on c.cliente_id = v.cliente_id
where t.motivo is null and t.motivo_revision is null
