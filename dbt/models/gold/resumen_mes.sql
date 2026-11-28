-- Cómo viene cada mes calendario (en monto). El mes de la fecha de referencia puede estar incompleto:
-- para compararlo se usa el mismo período (mismos días) del mes anterior.
with parametros as (
    select fecha_referencia from {{ ref('silver_parametros') }}
),

ventas as (
    select *, date_trunc('month', fecha)::date as mes from {{ ref('silver_ventas') }}
),

meses as (
    select
        v.mes,
        sum(v.monto) as monto_total,
        sum(v.cantidad) as cantidad_total,
        count(distinct (v.cliente_id, v.fecha)) as pedidos,
        count(distinct v.cliente_id) as clientes_activos,
        least(last_day(v.mes), any_value(p.fecha_referencia) - 1) - v.mes + 1 as dias_con_datos,
        last_day(v.mes) < any_value(p.fecha_referencia) as mes_completo,
        v.mes = date_trunc('month', any_value(p.fecha_referencia) - 1)::date as es_mes_actual
    from ventas as v
    cross join parametros as p
    group by v.mes
),

mismo_periodo as (
    select m.mes, sum(v.monto) as monto
    from meses as m
    join ventas as v
        on v.mes = (m.mes - interval 1 month)::date
        and day(v.fecha) <= m.dias_con_datos
    group by m.mes
)

select
    m.mes::date as mes,
    m.monto_total::decimal(18, 2) as monto_total,
    m.cantidad_total::decimal(18, 3) as cantidad_total,
    m.pedidos::integer as pedidos,
    m.clientes_activos::integer as clientes_activos,
    round(m.monto_total / m.pedidos, 2)::decimal(18, 2) as ticket_promedio,
    m.dias_con_datos::integer as dias_con_datos,
    m.mes_completo::boolean as mes_completo,
    m.es_mes_actual::boolean as es_mes_actual,
    round(m.monto_total / nullif(lag(m.monto_total) over (order by m.mes), 0) - 1, 3)::double as variacion_monto_mes_anterior,
    mp.monto::decimal(18, 2) as monto_mes_anterior_mismo_periodo,
    round(m.monto_total / nullif(mp.monto, 0) - 1, 3)::double as variacion_mismo_periodo
from meses as m
left join mismo_periodo as mp using (mes)
