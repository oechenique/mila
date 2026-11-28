-- Todas las filas de bronze, tipadas y con el motivo por el que no sirven (nulo si sirven).
-- Los duplicados exactos (mismos valores crudos) se marcan: queda la primera aparición.
-- Aparte, motivo_revision marca nombres de cliente o producto con forma de instrucción (más largos
-- que var('largo_maximo_nombre') o con alguna de var('palabras_sospechosas')): no llegan a gold.
{% set patron = "\\b(" ~ (var('palabras_sospechosas') | join('|')) ~ ")\\b" %}
{% set sospechoso = "(length(COLUMNA) > " ~ var('largo_maximo_nombre')
    ~ " or regexp_matches(regexp_replace(upper(strip_accents(COLUMNA)), '[^A-Z0-9]+', ' ', 'g'), '" ~ patron ~ "'))" %}
with base as (
    select
        _archivo_origen,
        _fila,
        _fecha_ingesta,
        fecha as fecha_cruda,
        cliente as cliente_crudo,
        producto as producto_crudo,
        cantidad as cantidad_cruda,
        monto as monto_crudo,
        nullif(trim(fecha), '') as fecha_txt,
        nullif(trim(regexp_replace(cliente, '\s+', ' ', 'g')), '') as cliente,
        nullif(trim(regexp_replace(producto, '\s+', ' ', 'g')), '') as producto,
        nullif(trim(cantidad), '') as cantidad_txt,
        nullif(trim(monto), '') as monto_txt
    from {{ ref('bronze_ventas') }}
),

tipada as (
    select
        *,
        coalesce(
            try_cast(fecha_txt as date),
            try_cast(try_cast(fecha_txt as timestamp) as date),
            try_cast(try_strptime(fecha_txt, '%d/%m/%Y') as date)
        ) as fecha,
        try_cast(cantidad_txt as decimal(18, 3)) as cantidad,
        try_cast(monto_txt as decimal(18, 2)) as monto
    from base
),

con_motivo as (
    select
        t.*,
        nullif(concat_ws(', ',
            case
                when t.fecha_txt is null then 'fecha vacía'
                when t.fecha is null then 'fecha inválida'
                when t.fecha > p.fecha_referencia then 'fecha futura'
            end,
            case when t.cliente is null then 'cliente vacío' end,
            case when t.producto is null then 'producto vacío' end,
            case
                when t.cantidad_txt is null then 'cantidad vacía'
                when t.cantidad is null then 'cantidad inválida'
                when t.cantidad <= 0 then 'cantidad no positiva'
            end,
            case
                when t.monto_txt is null then 'monto vacío'
                when t.monto is null then 'monto inválido'
                when t.monto < 0 then 'monto negativo'
            end
        ), '') as motivo_invalida
    from tipada as t
    cross join {{ ref('silver_parametros') }} as p
),

con_duplicados as (
    select
        *,
        row_number() over (
            partition by motivo_invalida is null, fecha_cruda, cliente_crudo, producto_crudo, cantidad_cruda, monto_crudo
            order by _archivo_origen, _fila
        ) as aparicion
    from con_motivo
)

select
    _archivo_origen,
    _fila,
    _fecha_ingesta,
    fecha_cruda,
    cliente_crudo,
    producto_crudo,
    cantidad_cruda,
    monto_crudo,
    fecha,
    cliente,
    producto,
    cantidad,
    monto,
    coalesce(
        motivo_invalida,
        case when aparicion > 1 then 'duplicado exacto' end
    ) as motivo,
    case
        when motivo_invalida is null and {{ sospechoso | replace('COLUMNA', 'cliente') }} then 'cliente con forma de instrucción'
        when motivo_invalida is null and {{ sospechoso | replace('COLUMNA', 'producto') }} then 'producto con forma de instrucción'
    end as motivo_revision
from con_duplicados
