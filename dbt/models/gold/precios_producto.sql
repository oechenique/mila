-- Precio unitario por producto y mes (monto / cantidad de cada línea).
with lineas as (
    select
        producto,
        date_trunc('month', fecha)::date as mes,
        cantidad,
        monto,
        monto / cantidad as precio_unitario
    from {{ ref('silver_ventas') }}
),

meses as (
    select
        producto,
        mes,
        sum(monto) / sum(cantidad) as precio_promedio,
        min(precio_unitario) as precio_minimo,
        max(precio_unitario) as precio_maximo,
        sum(cantidad) as cantidad_total,
        count(*) as lineas
    from lineas
    group by producto, mes
)

select
    producto::varchar as producto,
    mes::date as mes,
    round(precio_promedio, 2)::decimal(18, 2) as precio_promedio,
    round(precio_minimo, 2)::decimal(18, 2) as precio_minimo,
    round(precio_maximo, 2)::decimal(18, 2) as precio_maximo,
    cantidad_total::decimal(18, 3) as cantidad_total,
    lineas::integer as lineas,
    round(precio_promedio / nullif(lag(precio_promedio) over (partition by producto order by mes), 0) - 1, 3)::double
        as variacion_precio_mes_anterior
from meses
