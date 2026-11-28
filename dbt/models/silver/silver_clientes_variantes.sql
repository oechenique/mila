-- Golden record de clientes (CLAUDE.md, Etapa 2): cada variante de nombre escrita en las ventas
-- válidas apunta a un cliente. Pasos:
--   1. alias a mano (seed alias_clientes) ganan sobre las reglas;
--   2. normalizar: mayúsculas, sin acentos ni puntuación, letras sueltas juntas ("S.R.L." -> "SRL");
--   3. abreviaturas a palabra completa (seed abreviaturas);
--   4. separar el rubro inicial (seed rubros): la clave es lo que queda ("DON JUAN");
--   5. veto: una clave con rubros distintos no se une (cada rubro queda como cliente aparte).
with ventas as (
    select cliente, fecha
    from {{ ref('silver_ventas_tipadas') }}
    where motivo is null and motivo_revision is null
),

variantes as (
    select cliente as variante, count(distinct fecha) as pedidos, count(*) as filas
    from ventas
    group by cliente
),

alias as (
    select upper(strip_accents(trim(variante))) as variante_alias, trim(cliente_canonico) as cliente_canonico
    from {{ ref('alias_clientes') }}
),

normalizadas as (
    select
        v.*,
        a.cliente_canonico,
        trim(regexp_replace(
            regexp_replace(
                regexp_replace(upper(strip_accents(coalesce(a.cliente_canonico, v.variante))), '\b([A-Z])\.', '\1', 'g'),
                '[^A-Z0-9]+', ' ', 'g'),
            '\s+', ' ', 'g')) as nombre_norm
    from variantes as v
    left join alias as a on upper(strip_accents(v.variante)) = a.variante_alias
),

tokens as (
    select
        variante,
        unnest(range(1, len(string_split(nombre_norm, ' ')) + 1)) as pos,
        unnest(string_split(nombre_norm, ' ')) as token
    from normalizadas
),

expandidas as (
    select t.variante, list(coalesce(ab.palabra, t.token) order by t.pos) as palabras
    from tokens as t
    left join {{ ref('abreviaturas') }} as ab on ab.abreviatura = t.token
    group by t.variante
),

con_rubro as (
    select
        n.*,
        case when r.rubro is not null and len(e.palabras) > 1 then r.rubro end as rubro,
        case
            when r.rubro is not null and len(e.palabras) > 1 then array_to_string(e.palabras[2:], ' ')
            else array_to_string(e.palabras, ' ')
        end as clave
    from normalizadas as n
    join expandidas as e using (variante)
    left join {{ ref('rubros') }} as r on r.rubro = e.palabras[1]
),

con_veto as (
    select
        *,
        count(distinct rubro) over (partition by clave) > 1 as vetada
    from con_rubro
)

select
    variante,
    substr(md5(case when vetada then clave || ' | ' || coalesce(rubro, 'SIN RUBRO') else clave end), 1, 12) as cliente_id,
    nombre_norm,
    rubro,
    clave,
    case when cliente_canonico is not null then 'alias' else 'regla' end as metodo,
    cliente_canonico,
    vetada,
    pedidos,
    filas
from con_veto
