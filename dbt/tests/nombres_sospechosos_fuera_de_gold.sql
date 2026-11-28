-- Ningún nombre con forma de instrucción llega a gold (vale para cualquier dato, no solo el ejemplo).
{% set patron = "\b(" ~ (var('palabras_sospechosas') | join('|')) ~ ")\b" %}
with nombres as (
    select 'metricas_cliente' as tabla, cliente as nombre from {{ ref('metricas_cliente') }}
    union all select 'visitas_semana', cliente from {{ ref('visitas_semana') }}
    union all select 'clientes_perdidos', cliente from {{ ref('clientes_perdidos') }}
    union all select 'precios_producto', producto from {{ ref('precios_producto') }}
)
select tabla, nombre
from nombres
where length(nombre) > {{ var('largo_maximo_nombre') }}
   or regexp_matches(regexp_replace(upper(strip_accents(nombre)), '[^A-Z0-9]+', ' ', 'g'), '{{ patron }}')
