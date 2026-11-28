-- Pares de clientes que podrían ser el mismo y no se unieron solos. Lo dudoso no se fuerza:
-- lo resuelve el dueño cargando un alias en seeds/alias_clientes.csv.
--   rubros distintos: misma clave con rubros distintos (veto).
--   nombre parecido: similitud Jaro-Winkler de las claves desde var('similitud_revision').
with clientes as (
    select distinct
        cliente_id,
        case when vetada then clave || ' | ' || coalesce(rubro, 'SIN RUBRO') else clave end as clave_cliente,
        clave
    from {{ ref('silver_clientes_variantes') }}
),

pares as (
    select
        a.cliente_id as cliente_id_a,
        b.cliente_id as cliente_id_b,
        a.clave_cliente as clave_a,
        b.clave_cliente as clave_b,
        case when a.clave = b.clave then 'rubros distintos' else 'nombre parecido' end as tipo,
        jaro_winkler_similarity(a.clave, b.clave) as similitud
    from clientes as a
    join clientes as b on a.cliente_id < b.cliente_id
)

select cliente_id_a, cliente_id_b, clave_a, clave_b, tipo, round(similitud, 3) as similitud
from pares
where tipo = 'rubros distintos' or similitud >= {{ var('similitud_revision') }}
