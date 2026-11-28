-- Métricas por cliente contra la fecha de referencia. Un pedido = un cliente en una fecha.
--   frecuencia habitual: mediana de días entre pedidos consecutivos.
--   atraso: días sin comprar / frecuencia habitual.
--   variación de volumen: cantidad promedio por pedido en las últimas N semanas contra las N
--   anteriores. Por pedido y no total: así no depende de cuántos pedidos caen en cada ventana
--   (comprar menos seguido ya lo mide el atraso).
--   productos dejados: habituales (en al menos la mitad de los pedidos previos) que no aparecen
--   en ninguno de los últimos pedidos.
{% set dias_ventana = 7 * var('semanas_ventana') %}
{% set recientes = var('pedidos_recientes') %}
{% set previos = var('pedidos_previos') %}
{% set ventana_actual = "pe.fecha >= p.fecha_referencia - " ~ dias_ventana ~ " and pe.fecha < p.fecha_referencia" %}
{% set ventana_previa = "pe.fecha >= p.fecha_referencia - " ~ (2 * dias_ventana) ~ " and pe.fecha < p.fecha_referencia - " ~ dias_ventana %}

with parametros as (
    select fecha_referencia from {{ ref('silver_parametros') }}
),

ventas as (
    select * from {{ ref('silver_ventas') }}
),

pedidos as (
    select
        cliente_id,
        fecha,
        sum(cantidad) as cantidad,
        row_number() over (partition by cliente_id order by fecha desc) as desde_el_final
    from ventas
    group by cliente_id, fecha
),

intervalos as (
    select cliente_id, fecha - lag(fecha) over (partition by cliente_id order by fecha) as dias
    from pedidos
),

frecuencia as (
    select cliente_id, median(dias) as frecuencia
    from intervalos
    where dias is not null
    group by cliente_id
),

resumen as (
    select
        pe.cliente_id,
        min(pe.fecha) as primera_compra,
        max(pe.fecha) as ultima_compra,
        count(*) as pedidos,
        count(*) filter (where {{ ventana_actual }}) as pedidos_ventana_actual,
        count(*) filter (where {{ ventana_previa }}) as pedidos_ventana_previa,
        avg(pe.cantidad) filter (where {{ ventana_actual }}) as volumen_por_pedido_actual,
        avg(pe.cantidad) filter (where {{ ventana_previa }}) as volumen_por_pedido_previo,
        max(pe.cantidad) filter (where pe.desde_el_final = 1) as ultimo,
        max(pe.cantidad) filter (where pe.desde_el_final = 2) as anteultimo,
        max(pe.cantidad) filter (where pe.desde_el_final = 3) as antepenultimo,
        any_value(p.fecha_referencia) as fecha_referencia
    from pedidos as pe
    cross join parametros as p
    group by pe.cliente_id
),

lineas as (
    select v.cliente_id, v.fecha, v.producto, pe.desde_el_final
    from ventas as v
    join pedidos as pe using (cliente_id, fecha)
),

pedidos_previos as (
    select cliente_id, count(*) as total
    from pedidos
    where desde_el_final between {{ recientes + 1 }} and {{ recientes + previos }}
    group by cliente_id
),

habituales as (
    select l.cliente_id, l.producto
    from lineas as l
    join pedidos_previos as pp using (cliente_id)
    where l.desde_el_final between {{ recientes + 1 }} and {{ recientes + previos }}
    group by l.cliente_id, l.producto, pp.total
    having count(distinct l.fecha) >= 0.5 * pp.total
),

recientes as (
    select distinct cliente_id, producto
    from lineas
    where desde_el_final <= {{ recientes }}
),

dejados as (
    select h.cliente_id, string_agg(h.producto, ', ' order by h.producto) as productos_dejados
    from habituales as h
    left join recientes as r using (cliente_id, producto)
    where r.producto is null
    group by h.cliente_id
)

select
    r.cliente_id::varchar as cliente_id,
    c.nombre::varchar as cliente,
    r.fecha_referencia::date as fecha_referencia,
    r.primera_compra::date as primera_compra,
    r.ultima_compra::date as ultima_compra,
    r.pedidos::integer as pedidos,
    f.frecuencia::double as frecuencia_habitual_dias,
    (r.fecha_referencia - r.ultima_compra)::integer as dias_sin_comprar,
    round((r.fecha_referencia - r.ultima_compra) / f.frecuencia, 2)::double as atraso,
    r.pedidos_ventana_actual::integer as pedidos_ventana_actual,
    r.pedidos_ventana_previa::integer as pedidos_ventana_previa,
    round(r.volumen_por_pedido_actual, 3)::decimal(18, 3) as volumen_por_pedido_actual,
    round(r.volumen_por_pedido_previo, 3)::decimal(18, 3) as volumen_por_pedido_previo,
    round(r.volumen_por_pedido_actual / nullif(r.volumen_por_pedido_previo, 0) - 1, 3)::double as variacion_volumen,
    coalesce(r.antepenultimo > r.anteultimo and r.anteultimo > r.ultimo, false)::boolean as ultimos_pedidos_en_baja,
    d.productos_dejados::varchar as productos_dejados
from resumen as r
join {{ ref('silver_clientes') }} as c using (cliente_id)
left join frecuencia as f using (cliente_id)
left join dejados as d using (cliente_id)
