-- Clientes que no compran hace más de var('atraso_perdido') veces su frecuencia habitual.
-- No entran en visitas_semana: Mila los menciona aparte. Primero los perdidos más recientes.
select
    row_number() over (order by dias_sin_comprar, cliente)::integer as orden,
    cliente_id::varchar as cliente_id,
    cliente::varchar as cliente,
    fecha_referencia::date as fecha_referencia,
    ultima_compra::date as ultima_compra,
    dias_sin_comprar::integer as dias_sin_comprar,
    frecuencia_habitual_dias::double as frecuencia_habitual_dias,
    atraso::double as atraso,
    pedidos::integer as pedidos
from {{ ref('metricas_cliente') }}
where atraso > {{ var('atraso_perdido') }}
