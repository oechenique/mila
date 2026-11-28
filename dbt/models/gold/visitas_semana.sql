-- A quién visitar esta semana y por qué. Un cliente aparece una sola vez, con su motivo más urgente.
-- Los perdidos (atraso mayor a var('atraso_perdido')) no entran: están en clientes_perdidos.
-- `prioridad` es el orden explícito (1 = la visita más urgente). Grupos, de más a menos urgente:
--   Dejó de comprar: atraso desde var('atraso_dejo_de_comprar'). Primero los perdidos más recientes.
--   Viene atrasado: atraso desde var('atraso_atrasado'). Primero los más atrasados.
--   Dejó de llevar productos: tiene productos_dejados. Primero las caídas de volumen más grandes.
--   Bajó el volumen: variación hasta var('caida_volumen'). Primero las caídas más grandes.
--   Viene creciendo (buena noticia): variación desde var('suba_volumen'). Primero las subas más grandes.
with clasificados as (
    select
        *,
        case
            when atraso >= {{ var('atraso_dejo_de_comprar') }} then 1
            when atraso >= {{ var('atraso_atrasado') }} then 2
            when productos_dejados is not null then 3
            when variacion_volumen <= {{ var('caida_volumen') }} then 4
            when variacion_volumen >= {{ var('suba_volumen') }} then 5
        end as grupo
    from {{ ref('metricas_cliente') }}
    where atraso is null or atraso <= {{ var('atraso_perdido') }}
)

select
    row_number() over (
        order by
            grupo,
            case grupo
                when 1 then dias_sin_comprar::double
                when 2 then -atraso
                when 3 then coalesce(variacion_volumen, 0)
                when 4 then variacion_volumen
                when 5 then -variacion_volumen
            end,
            cliente
    )::integer as prioridad,
    cliente_id::varchar as cliente_id,
    cliente::varchar as cliente,
    (case grupo
        when 1 then 'Dejó de comprar'
        when 2 then 'Viene atrasado'
        when 3 then 'Dejó de llevar productos'
        when 4 then 'Bajó el volumen'
        when 5 then 'Viene creciendo'
    end)::varchar as motivo,
    (grupo = 5)::boolean as es_buena_noticia,
    fecha_referencia::date as fecha_referencia,
    ultima_compra::date as ultima_compra,
    dias_sin_comprar::integer as dias_sin_comprar,
    frecuencia_habitual_dias::double as frecuencia_habitual_dias,
    variacion_volumen::double as variacion_volumen,
    ultimos_pedidos_en_baja::boolean as ultimos_pedidos_en_baja,
    productos_dejados::varchar as productos_dejados
from clasificados
where grupo is not null
