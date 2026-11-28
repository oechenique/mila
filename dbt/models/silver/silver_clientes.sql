-- Un cliente por fila. Nombre a mostrar: el alias si lo hay; si no, la variante con más pedidos.
with variantes as (
    select * from {{ ref('silver_clientes_variantes') }}
),

nombre as (
    select
        cliente_id,
        arg_max(coalesce(cliente_canonico, variante), (cliente_canonico is not null, pedidos, filas, variante)) as nombre
    from variantes
    group by cliente_id
),

en_revision as (
    select cliente_id_a as cliente_id from {{ ref('silver_clientes_revision') }}
    union
    select cliente_id_b from {{ ref('silver_clientes_revision') }}
)

select
    v.cliente_id,
    n.nombre,
    min(v.clave) as clave,
    max(v.rubro) as rubro,
    count(*) as variantes,
    string_agg(v.variante, ' / ' order by v.pedidos desc, v.variante) as nombres_vistos,
    sum(v.pedidos) as pedidos,
    v.cliente_id in (select cliente_id from en_revision) as en_revision
from variantes as v
join nombre as n using (cliente_id)
group by v.cliente_id, n.nombre
