-- A quién visitar esta semana y por qué, en orden. Un cliente aparece una sola vez, con su motivo
-- más urgente:
--   1. Dejó de comprar: atraso desde var('atraso_dejo_de_comprar'). Primero los perdidos más recientes.
--   2. Viene atrasado: atraso desde var('atraso_atrasado'). Primero los más atrasados.
--   3. Dejó de llevar productos: tiene productos_dejados. Primero las caídas de volumen más grandes.
--   4. Bajó el volumen: variación hasta var('caida_volumen'). Primero las caídas más grandes.
--   5. Viene creciendo: variación desde var('suba_volumen'). Primero las subas más grandes.
with clasificados as (
    select
        *,
        case
            when atraso >= {{ var('atraso_dejo_de_comprar') }} then 1
            when atraso >= {{ var('atraso_atrasado') }} then 2
            when productos_dejados is not null then 3
            when variacion_volumen <= {{ var('caida_volumen') }} then 4
            when variacion_volumen >= {{ var('suba_volumen') }} then 5
        end as prioridad
    from {{ ref('metricas_cliente') }}
)

select
    row_number() over (
        order by
            prioridad,
            case prioridad
                when 1 then dias_sin_comprar::double
                when 2 then -atraso
                when 3 then coalesce(variacion_volumen, 0)
                when 4 then variacion_volumen
                when 5 then -variacion_volumen
            end,
            cliente
    )::integer as orden,
    cliente_id::varchar as cliente_id,
    cliente::varchar as cliente,
    prioridad::integer as prioridad,
    (case prioridad
        when 1 then 'Dejó de comprar'
        when 2 then 'Viene atrasado'
        when 3 then 'Dejó de llevar productos'
        when 4 then 'Bajó el volumen'
        when 5 then 'Viene creciendo'
    end)::varchar as motivo,
    fecha_referencia::date as fecha_referencia,
    ultima_compra::date as ultima_compra,
    dias_sin_comprar::integer as dias_sin_comprar,
    frecuencia_habitual_dias::double as frecuencia_habitual_dias,
    variacion_volumen::double as variacion_volumen,
    ultimos_pedidos_en_baja::boolean as ultimos_pedidos_en_baja,
    productos_dejados::varchar as productos_dejados
from clasificados
where prioridad is not null
