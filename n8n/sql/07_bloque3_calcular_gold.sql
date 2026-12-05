-- Bloque 3 · Silver y gold en Postgres: port de dbt/models a una función por usuario.
-- Se aplica una vez con query_database (MCP de Lovable), con aprobación del dueño del repo.
--
-- mila.calcular_gold(user_id, fecha_referencia) borra y recalcula rechazos, revisión de nombres y las
-- cinco tablas tipo gold de ese usuario a partir de mila.ventas_crudas. Misma lógica que dbt:
--   silver_ventas_tipadas  → pg_temp._tipadas
--   silver_clientes_*      → pg_temp._variantes, pg_temp._clientes (sin alias a mano ni Jaro-Winkler)
--   silver_ventas          → pg_temp._ventas
--   gold/*                 → mila.metricas_cliente, visitas_semana, clientes_perdidos, resumen_mes, precios_producto
--
-- Diferencias con DuckDB que se resuelven acá para dar igual:
--   - try_cast no existe: mila.texto_a_fecha y mila.texto_a_decimal validan con pg_input_is_valid.
--     DateStyle de la base es MDY: dd/mm/aaaa se arma a mano, nunca con un cast directo.
--   - strip_accents → extensions.unaccent con el diccionario calificado (search_path vacío).
--   - \b de DuckDB → \y de Postgres (en Postgres \b es backspace).
--   - Orden y min/max de textos con COLLATE "C": DuckDB compara por bytes y la base usa en_US.UTF-8.
--   - string_split('') de DuckDB da [''] y string_to_array('') da {}: se iguala a mano.
--   - count(DISTINCT) no se puede usar como ventana: el veto se calcula con GROUP BY.
--   - DuckDB divide decimales en double y Postgres en numeric: los redondeos pueden diferir en el
--     último decimal en casos límite. El test de los dos motores compara números con tolerancia.
--
-- Es SECURITY INVOKER y nadie tiene EXECUTE: en el Bloque 3 la corre postgres para cargar la demo.
-- En el Bloque 4 la ingesta la llama desde una función de mila_escritor con mila.usuario_actual().

-- Helpers de tipado -----------------------------------------------------------

-- Texto a fecha como el coalesce de silver_ventas_tipadas: aaaa-mm-dd, aaaa-mm-dd hh:mm[:ss], dd/mm/aaaa.
CREATE FUNCTION mila.texto_a_fecha(p_texto text) RETURNS date
  LANGUAGE sql STABLE SET search_path = ''
AS $$
  SELECT CASE
    WHEN p_texto ~ '^\d{4}-\d{1,2}-\d{1,2}$'
         AND pg_catalog.pg_input_is_valid(p_texto, 'date')
      THEN p_texto::date
    WHEN p_texto ~ '^\d{4}-\d{1,2}-\d{1,2}[ T]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?$'
         AND pg_catalog.pg_input_is_valid(p_texto, 'timestamp')
      THEN p_texto::timestamp::date
    WHEN p_texto ~ '^\d{1,2}/\d{1,2}/\d{4}$'
         AND pg_catalog.pg_input_is_valid(
               split_part(p_texto, '/', 3) || '-' || split_part(p_texto, '/', 2) || '-' || split_part(p_texto, '/', 1),
               'date')
      THEN (split_part(p_texto, '/', 3) || '-' || split_part(p_texto, '/', 2) || '-' || split_part(p_texto, '/', 1))::date
  END
$$;

-- Texto a decimal(18, escala). Solo números escritos con punto: 'N/D', '12,5', 'NaN' o 'Infinity' dan null.
CREATE FUNCTION mila.texto_a_decimal(p_texto text, p_escala integer) RETURNS numeric
  LANGUAGE sql STABLE SET search_path = ''
AS $$
  SELECT CASE
    WHEN p_texto ~ '^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$'
         AND pg_catalog.pg_input_is_valid(p_texto, 'numeric(18,' || p_escala || ')')
      THEN round(p_texto::numeric, p_escala)
  END
$$;

-- Mayúsculas, sin acentos y solo letras y dígitos separados por un espacio (para el filtro de instrucciones).
CREATE FUNCTION mila.texto_normalizado(p_texto text) RETURNS text
  LANGUAGE sql STABLE SET search_path = ''
AS $$
  SELECT regexp_replace(upper(extensions.unaccent('extensions.unaccent'::regdictionary, p_texto)), '[^A-Z0-9]+', ' ', 'g')
$$;

-- Cálculo ---------------------------------------------------------------------

CREATE FUNCTION mila.calcular_gold(p_user_id uuid, p_fecha_referencia date) RETURNS void
  LANGUAGE plpgsql SECURITY INVOKER SET search_path = ''
AS $$
DECLARE
  par            mila.parametros_pipeline;
  v_patron       text;
  v_dias_ventana integer;
BEGIN
  IF p_user_id IS NULL OR p_fecha_referencia IS NULL THEN
    RAISE EXCEPTION 'parametros invalidos' USING ERRCODE = '22023';
  END IF;

  SELECT * INTO STRICT par FROM mila.parametros_pipeline;
  v_patron := '\y(' || array_to_string(par.palabras_sospechosas, '|') || ')\y';
  v_dias_ventana := 7 * par.semanas_ventana;

  DELETE FROM mila.rechazos          WHERE user_id = p_user_id;
  DELETE FROM mila.revision_nombres  WHERE user_id = p_user_id;
  DELETE FROM mila.metricas_cliente  WHERE user_id = p_user_id;
  DELETE FROM mila.visitas_semana    WHERE user_id = p_user_id;
  DELETE FROM mila.clientes_perdidos WHERE user_id = p_user_id;
  DELETE FROM mila.resumen_mes       WHERE user_id = p_user_id;
  DELETE FROM mila.precios_producto  WHERE user_id = p_user_id;

  DROP TABLE IF EXISTS pg_temp._tipadas, pg_temp._variantes, pg_temp._clientes, pg_temp._ventas;

  -- silver_ventas_tipadas ----------------------------------------------------
  -- Columnas explícitas + INSERT: CREATE TABLE AS es un comando de utilidad y no recibe variables de PL/pgSQL.
  CREATE TEMP TABLE _tipadas (
    archivo_origen text, fila integer, fecha_ingesta timestamptz,
    fecha_cruda text, cliente_crudo text, producto_crudo text, cantidad_cruda text, monto_crudo text,
    fecha date, cliente text, producto text, cantidad numeric, monto numeric,
    motivo text, motivo_revision text
  ) ON COMMIT DROP;

  INSERT INTO pg_temp._tipadas
  WITH base AS (
    SELECT
      c.archivo_origen, c.fila, c.fecha_ingesta,
      c.fecha AS fecha_cruda, c.cliente AS cliente_crudo, c.producto AS producto_crudo,
      c.cantidad AS cantidad_cruda, c.monto AS monto_crudo,
      nullif(trim(c.fecha), '') AS fecha_txt,
      nullif(trim(regexp_replace(c.cliente, '\s+', ' ', 'g')), '') AS cliente,
      nullif(trim(regexp_replace(c.producto, '\s+', ' ', 'g')), '') AS producto,
      nullif(trim(c.cantidad), '') AS cantidad_txt,
      nullif(trim(c.monto), '') AS monto_txt
    FROM mila.ventas_crudas c
    WHERE c.user_id = p_user_id
  ),
  tipada AS (
    SELECT b.*,
      mila.texto_a_fecha(b.fecha_txt) AS fecha,
      mila.texto_a_decimal(b.cantidad_txt, 3) AS cantidad,
      mila.texto_a_decimal(b.monto_txt, 2) AS monto
    FROM base b
  ),
  con_motivo AS (
    SELECT t.*,
      nullif(concat_ws(', ',
        CASE
          WHEN t.fecha_txt IS NULL THEN 'fecha vacía'
          WHEN t.fecha IS NULL THEN 'fecha inválida'
          WHEN t.fecha > p_fecha_referencia THEN 'fecha futura'
        END,
        CASE WHEN t.cliente IS NULL THEN 'cliente vacío' END,
        CASE WHEN t.producto IS NULL THEN 'producto vacío' END,
        CASE
          WHEN t.cantidad_txt IS NULL THEN 'cantidad vacía'
          WHEN t.cantidad IS NULL THEN 'cantidad inválida'
          WHEN t.cantidad <= 0 THEN 'cantidad no positiva'
        END,
        CASE
          WHEN t.monto_txt IS NULL THEN 'monto vacío'
          WHEN t.monto IS NULL THEN 'monto inválido'
          WHEN t.monto < 0 THEN 'monto negativo'
        END
      ), '') AS motivo_invalida
    FROM tipada t
  ),
  con_duplicados AS (
    SELECT m.*,
      row_number() OVER (
        PARTITION BY m.motivo_invalida IS NULL, m.fecha_cruda, m.cliente_crudo, m.producto_crudo,
                     m.cantidad_cruda, m.monto_crudo
        ORDER BY m.archivo_origen COLLATE "C", m.fila
      ) AS aparicion
    FROM con_motivo m
  )
  SELECT
    d.archivo_origen, d.fila, d.fecha_ingesta,
    d.fecha_cruda, d.cliente_crudo, d.producto_crudo, d.cantidad_cruda, d.monto_crudo,
    d.fecha, d.cliente, d.producto, d.cantidad, d.monto,
    coalesce(d.motivo_invalida, CASE WHEN d.aparicion > 1 THEN 'duplicado exacto' END) AS motivo,
    CASE
      WHEN d.motivo_invalida IS NULL
           AND (length(d.cliente) > par.largo_maximo_nombre OR mila.texto_normalizado(d.cliente) ~ v_patron)
        THEN 'cliente con forma de instrucción'
      WHEN d.motivo_invalida IS NULL
           AND (length(d.producto) > par.largo_maximo_nombre OR mila.texto_normalizado(d.producto) ~ v_patron)
        THEN 'producto con forma de instrucción'
    END AS motivo_revision
  FROM con_duplicados d;

  -- silver_rechazos y silver_revision_nombres ----------------------------------
  INSERT INTO mila.rechazos (user_id, archivo_origen, fila, fecha, cliente, producto, cantidad, monto, motivo, fecha_ingesta)
  SELECT p_user_id, t.archivo_origen, t.fila, t.fecha_cruda, t.cliente_crudo, t.producto_crudo,
         t.cantidad_cruda, t.monto_crudo, t.motivo, t.fecha_ingesta
  FROM pg_temp._tipadas t
  WHERE t.motivo IS NOT NULL;

  INSERT INTO mila.revision_nombres (user_id, motivo, nombre, filas, archivo_origen, primera_fila)
  SELECT p_user_id, x.motivo, x.nombre, count(*), min(x.archivo_origen COLLATE "C"), min(x.fila)
  FROM (
    SELECT t.motivo_revision AS motivo,
           CASE WHEN t.motivo_revision LIKE 'cliente%' THEN t.cliente ELSE t.producto END AS nombre,
           t.archivo_origen, t.fila
    FROM pg_temp._tipadas t
    WHERE t.motivo_revision IS NOT NULL
  ) x
  GROUP BY x.motivo, x.nombre;

  -- silver_clientes_variantes ----------------------------------------------------
  CREATE TEMP TABLE _variantes ON COMMIT DROP AS
  WITH variantes AS (
    SELECT t.cliente AS variante, count(DISTINCT t.fecha) AS pedidos, count(*) AS filas
    FROM pg_temp._tipadas t
    WHERE t.motivo IS NULL AND t.motivo_revision IS NULL
    GROUP BY t.cliente
  ),
  normalizadas AS (
    SELECT v.*,
      trim(regexp_replace(
        regexp_replace(
          regexp_replace(upper(extensions.unaccent('extensions.unaccent'::regdictionary, v.variante)),
                         '\y([A-Z])\.', '\1', 'g'),
          '[^A-Z0-9]+', ' ', 'g'),
        '\s+', ' ', 'g')) AS nombre_norm
    FROM variantes v
  ),
  expandidas AS (
    SELECT n.variante, array_agg(coalesce(ab.palabra, tk.token) ORDER BY tk.pos) AS palabras
    FROM normalizadas n
    CROSS JOIN LATERAL unnest(
      CASE WHEN n.nombre_norm = '' THEN ARRAY[''] ELSE string_to_array(n.nombre_norm, ' ') END
    ) WITH ORDINALITY AS tk (token, pos)
    LEFT JOIN mila.abreviaturas ab ON ab.abreviatura = tk.token
    GROUP BY n.variante
  ),
  con_rubro AS (
    SELECT n.*,
      CASE WHEN r.rubro IS NOT NULL AND cardinality(e.palabras) > 1 THEN r.rubro END AS rubro,
      CASE
        WHEN r.rubro IS NOT NULL AND cardinality(e.palabras) > 1 THEN array_to_string(e.palabras[2:], ' ')
        ELSE array_to_string(e.palabras, ' ')
      END AS clave
    FROM normalizadas n
    JOIN expandidas e USING (variante)
    LEFT JOIN mila.rubros r ON r.rubro = e.palabras[1]
  ),
  vetos AS (
    SELECT c.clave, count(DISTINCT c.rubro) > 1 AS vetada
    FROM con_rubro c
    GROUP BY c.clave
  )
  SELECT
    c.variante,
    substr(md5(CASE WHEN vt.vetada THEN c.clave || ' | ' || coalesce(c.rubro, 'SIN RUBRO') ELSE c.clave END), 1, 12) AS cliente_id,
    c.nombre_norm, c.rubro, c.clave, vt.vetada, c.pedidos, c.filas
  FROM con_rubro c
  JOIN vetos vt USING (clave);

  -- silver_clientes: nombre a mostrar = la variante con más pedidos (desempate como arg_max de DuckDB).
  CREATE TEMP TABLE _clientes ON COMMIT DROP AS
  WITH nombre AS (
    SELECT DISTINCT ON (v.cliente_id) v.cliente_id, v.variante AS nombre
    FROM pg_temp._variantes v
    ORDER BY v.cliente_id, v.pedidos DESC, v.filas DESC, v.variante COLLATE "C" DESC
  )
  SELECT n.cliente_id, n.nombre
  FROM nombre n;

  -- silver_ventas ----------------------------------------------------------------
  CREATE TEMP TABLE _ventas ON COMMIT DROP AS
  SELECT t.fecha, v.cliente_id, c.nombre AS cliente, t.producto, t.cantidad, t.monto
  FROM pg_temp._tipadas t
  JOIN pg_temp._variantes v ON v.variante = t.cliente
  JOIN pg_temp._clientes c ON c.cliente_id = v.cliente_id
  WHERE t.motivo IS NULL AND t.motivo_revision IS NULL;

  -- gold: metricas_cliente --------------------------------------------------------
  INSERT INTO mila.metricas_cliente
  WITH pedidos AS (
    SELECT v.cliente_id, v.fecha, sum(v.cantidad) AS cantidad,
           row_number() OVER (PARTITION BY v.cliente_id ORDER BY v.fecha DESC) AS desde_el_final
    FROM pg_temp._ventas v
    GROUP BY v.cliente_id, v.fecha
  ),
  intervalos AS (
    SELECT pe.cliente_id, pe.fecha - lag(pe.fecha) OVER (PARTITION BY pe.cliente_id ORDER BY pe.fecha) AS dias
    FROM pedidos pe
  ),
  frecuencia AS (
    SELECT i.cliente_id, percentile_cont(0.5) WITHIN GROUP (ORDER BY i.dias) AS frecuencia
    FROM intervalos i
    WHERE i.dias IS NOT NULL
    GROUP BY i.cliente_id
  ),
  resumen AS (
    SELECT
      pe.cliente_id,
      min(pe.fecha) AS primera_compra,
      max(pe.fecha) AS ultima_compra,
      count(*) AS pedidos,
      count(*) FILTER (WHERE pe.fecha >= p_fecha_referencia - v_dias_ventana AND pe.fecha < p_fecha_referencia) AS pedidos_ventana_actual,
      count(*) FILTER (WHERE pe.fecha >= p_fecha_referencia - 2 * v_dias_ventana AND pe.fecha < p_fecha_referencia - v_dias_ventana) AS pedidos_ventana_previa,
      avg(pe.cantidad) FILTER (WHERE pe.fecha >= p_fecha_referencia - v_dias_ventana AND pe.fecha < p_fecha_referencia) AS volumen_actual,
      avg(pe.cantidad) FILTER (WHERE pe.fecha >= p_fecha_referencia - 2 * v_dias_ventana AND pe.fecha < p_fecha_referencia - v_dias_ventana) AS volumen_previo,
      max(pe.cantidad) FILTER (WHERE pe.desde_el_final = 1) AS ultimo,
      max(pe.cantidad) FILTER (WHERE pe.desde_el_final = 2) AS anteultimo,
      max(pe.cantidad) FILTER (WHERE pe.desde_el_final = 3) AS antepenultimo
    FROM pedidos pe
    GROUP BY pe.cliente_id
  ),
  lineas AS (
    SELECT v.cliente_id, v.fecha, v.producto, pe.desde_el_final
    FROM pg_temp._ventas v
    JOIN pedidos pe USING (cliente_id, fecha)
  ),
  pedidos_previos AS (
    SELECT pe.cliente_id, count(*) AS total
    FROM pedidos pe
    WHERE pe.desde_el_final BETWEEN par.pedidos_recientes + 1 AND par.pedidos_recientes + par.pedidos_previos
    GROUP BY pe.cliente_id
  ),
  habituales AS (
    SELECT l.cliente_id, l.producto
    FROM lineas l
    JOIN pedidos_previos pp USING (cliente_id)
    WHERE l.desde_el_final BETWEEN par.pedidos_recientes + 1 AND par.pedidos_recientes + par.pedidos_previos
    GROUP BY l.cliente_id, l.producto, pp.total
    HAVING count(DISTINCT l.fecha) >= 0.5 * pp.total
  ),
  recientes AS (
    SELECT DISTINCT l.cliente_id, l.producto
    FROM lineas l
    WHERE l.desde_el_final <= par.pedidos_recientes
  ),
  dejados AS (
    SELECT h.cliente_id, string_agg(h.producto, ', ' ORDER BY h.producto COLLATE "C") AS productos_dejados
    FROM habituales h
    LEFT JOIN recientes r USING (cliente_id, producto)
    WHERE r.producto IS NULL
    GROUP BY h.cliente_id
  )
  SELECT
    p_user_id,
    r.cliente_id,
    c.nombre,
    p_fecha_referencia,
    r.primera_compra,
    r.ultima_compra,
    r.pedidos::integer,
    f.frecuencia,
    (p_fecha_referencia - r.ultima_compra),
    round((p_fecha_referencia - r.ultima_compra)::numeric / f.frecuencia::numeric, 2)::double precision,
    r.pedidos_ventana_actual::integer,
    r.pedidos_ventana_previa::integer,
    round(r.volumen_actual, 3),
    round(r.volumen_previo, 3),
    round(r.volumen_actual / nullif(r.volumen_previo, 0) - 1, 3)::double precision,
    coalesce(r.antepenultimo > r.anteultimo AND r.anteultimo > r.ultimo, false),
    d.productos_dejados
  FROM resumen r
  JOIN pg_temp._clientes c USING (cliente_id)
  LEFT JOIN frecuencia f USING (cliente_id)
  LEFT JOIN dejados d USING (cliente_id);

  -- gold: visitas_semana ------------------------------------------------------------
  INSERT INTO mila.visitas_semana
  WITH clasificados AS (
    SELECT m.*,
      CASE
        WHEN m.atraso >= par.atraso_dejo_de_comprar THEN 1
        WHEN m.atraso >= par.atraso_atrasado THEN 2
        WHEN m.productos_dejados IS NOT NULL THEN 3
        WHEN m.variacion_volumen <= par.caida_volumen THEN 4
        WHEN m.variacion_volumen >= par.suba_volumen THEN 5
      END AS grupo
    FROM mila.metricas_cliente m
    WHERE m.user_id = p_user_id
      AND (m.atraso IS NULL OR m.atraso <= par.atraso_perdido)
  )
  SELECT
    p_user_id,
    row_number() OVER (
      ORDER BY
        k.grupo,
        CASE k.grupo
          WHEN 1 THEN k.dias_sin_comprar::double precision
          WHEN 2 THEN -k.atraso
          WHEN 3 THEN coalesce(k.variacion_volumen, 0)
          WHEN 4 THEN k.variacion_volumen
          WHEN 5 THEN -k.variacion_volumen
        END,
        k.cliente COLLATE "C"
    )::integer,
    k.cliente_id,
    k.cliente,
    CASE k.grupo
      WHEN 1 THEN 'Dejó de comprar'
      WHEN 2 THEN 'Viene atrasado'
      WHEN 3 THEN 'Dejó de llevar productos'
      WHEN 4 THEN 'Bajó el volumen'
      WHEN 5 THEN 'Viene creciendo'
    END,
    k.grupo = 5,
    k.fecha_referencia,
    k.ultima_compra,
    k.dias_sin_comprar,
    k.frecuencia_habitual_dias,
    k.variacion_volumen,
    k.ultimos_pedidos_en_baja,
    k.productos_dejados
  FROM clasificados k
  WHERE k.grupo IS NOT NULL;

  -- gold: clientes_perdidos -----------------------------------------------------------
  INSERT INTO mila.clientes_perdidos
  SELECT
    p_user_id,
    row_number() OVER (ORDER BY m.dias_sin_comprar, m.cliente COLLATE "C")::integer,
    m.cliente_id, m.cliente, m.fecha_referencia, m.ultima_compra, m.dias_sin_comprar,
    m.frecuencia_habitual_dias, m.atraso, m.pedidos
  FROM mila.metricas_cliente m
  WHERE m.user_id = p_user_id
    AND m.atraso > par.atraso_perdido;

  -- gold: resumen_mes ----------------------------------------------------------------
  INSERT INTO mila.resumen_mes
  WITH ventas AS (
    SELECT v.*, date_trunc('month', v.fecha)::date AS mes
    FROM pg_temp._ventas v
  ),
  meses AS (
    SELECT
      v.mes,
      sum(v.monto) AS monto_total,
      sum(v.cantidad) AS cantidad_total,
      count(DISTINCT v.cliente_id || '|' || v.fecha::text) AS pedidos,
      count(DISTINCT v.cliente_id) AS clientes_activos,
      least((v.mes + interval '1 month' - interval '1 day')::date, p_fecha_referencia - 1) - v.mes + 1 AS dias_con_datos,
      (v.mes + interval '1 month' - interval '1 day')::date < p_fecha_referencia AS mes_completo,
      v.mes = date_trunc('month', p_fecha_referencia - 1)::date AS es_mes_actual
    FROM ventas v
    GROUP BY v.mes
  ),
  mismo_periodo AS (
    SELECT m.mes, sum(v.monto) AS monto
    FROM meses m
    JOIN ventas v
      ON v.mes = (m.mes - interval '1 month')::date
     AND extract(day FROM v.fecha) <= m.dias_con_datos
    GROUP BY m.mes
  )
  SELECT
    p_user_id,
    m.mes,
    m.monto_total,
    m.cantidad_total,
    m.pedidos::integer,
    m.clientes_activos::integer,
    round(m.monto_total / m.pedidos, 2),
    m.dias_con_datos,
    m.mes_completo,
    m.es_mes_actual,
    round(m.monto_total / nullif(lag(m.monto_total) OVER (ORDER BY m.mes), 0) - 1, 3)::double precision,
    mp.monto,
    round(m.monto_total / nullif(mp.monto, 0) - 1, 3)::double precision
  FROM meses m
  LEFT JOIN mismo_periodo mp USING (mes);

  -- gold: precios_producto -----------------------------------------------------------
  INSERT INTO mila.precios_producto
  WITH lineas AS (
    SELECT v.producto, date_trunc('month', v.fecha)::date AS mes, v.cantidad, v.monto,
           v.monto / v.cantidad AS precio_unitario
    FROM pg_temp._ventas v
  ),
  meses AS (
    SELECT l.producto, l.mes,
      sum(l.monto) / sum(l.cantidad) AS precio_promedio,
      min(l.precio_unitario) AS precio_minimo,
      max(l.precio_unitario) AS precio_maximo,
      sum(l.cantidad) AS cantidad_total,
      count(*) AS lineas
    FROM lineas l
    GROUP BY l.producto, l.mes
  )
  SELECT
    p_user_id,
    m.producto,
    m.mes,
    round(m.precio_promedio, 2),
    round(m.precio_minimo, 2),
    round(m.precio_maximo, 2),
    m.cantidad_total,
    m.lineas::integer,
    round(m.precio_promedio / nullif(lag(m.precio_promedio) OVER (PARTITION BY m.producto ORDER BY m.mes), 0) - 1, 3)::double precision
  FROM meses m;

  DROP TABLE IF EXISTS pg_temp._tipadas, pg_temp._variantes, pg_temp._clientes, pg_temp._ventas;
END;
$$;

-- Sin EXECUTE para nadie: la corre el dueño (postgres) al cargar la demo. El Bloque 4 decide el GRANT.
REVOKE ALL ON FUNCTION mila.texto_a_fecha(text)            FROM PUBLIC;
REVOKE ALL ON FUNCTION mila.texto_a_decimal(text, integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION mila.texto_normalizado(text)        FROM PUBLIC;
REVOKE ALL ON FUNCTION mila.calcular_gold(uuid, date)      FROM PUBLIC;
