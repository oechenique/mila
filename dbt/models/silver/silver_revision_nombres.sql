-- Nombres de cliente o producto con forma de instrucción. Las filas que los tienen no llegan a gold:
-- quedan acá hasta que el dueño revise cómo están cargados en el Excel.
select
    motivo_revision as motivo,
    case when motivo_revision like 'cliente%' then cliente else producto end as nombre,
    count(*) as filas,
    min(_archivo_origen) as archivo_origen,
    min(_fila) as primera_fila
from {{ ref('silver_ventas_tipadas') }}
where motivo_revision is not null
group by all
