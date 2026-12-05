-- Bloque 3 · Tablas del pipeline en Postgres: ventas crudas, rechazos, revisión y tablas tipo gold.
-- Se aplica una vez con query_database (MCP de Lovable), con aprobación del dueño del repo.
-- Replica dbt/ (bronze → silver → gold) por usuario: cada tabla lleva user_id.
-- La demo usa un user_id fijo, mila.usuario_demo(), que no es de ningún usuario de Auth.
-- Por eso estas tablas no tienen FK a auth.users: los datos propios los borra borrar_mis_datos() (Bloque 4).

-- Usuario de la demo: el UUID nulo. auth.users nunca lo usa.
CREATE FUNCTION mila.usuario_demo() RETURNS uuid
  LANGUAGE sql IMMUTABLE SET search_path = ''
AS $$ SELECT '00000000-0000-0000-0000-000000000000'::uuid $$;
REVOKE ALL ON FUNCTION mila.usuario_demo() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION mila.usuario_demo() TO authenticated, mila_escritor;

-- Parámetros del pipeline -----------------------------------------------------
-- Copia de los vars de dbt/dbt_project.yml (los carga scripts/exportar_demo_postgres.py). Una sola fila.

CREATE TABLE mila.parametros_pipeline (
  id                     boolean PRIMARY KEY DEFAULT true CHECK (id),
  semanas_ventana        integer NOT NULL CHECK (semanas_ventana > 0),
  atraso_perdido         numeric NOT NULL,
  atraso_dejo_de_comprar numeric NOT NULL,
  atraso_atrasado        numeric NOT NULL,
  caida_volumen          numeric NOT NULL,
  suba_volumen           numeric NOT NULL,
  pedidos_recientes      integer NOT NULL CHECK (pedidos_recientes > 0),
  pedidos_previos        integer NOT NULL CHECK (pedidos_previos > 0),
  largo_maximo_nombre    integer NOT NULL CHECK (largo_maximo_nombre > 0),
  -- Solo mayúsculas, dígitos y espacios: se arma una expresión regular con ellas.
  palabras_sospechosas   text[]  NOT NULL CHECK (array_to_string(palabras_sospechosas, '|') ~ '^[A-Z0-9 |]+$')
);
COMMENT ON TABLE mila.parametros_pipeline IS 'Umbrales del pipeline, iguales a los vars de dbt_project.yml.';

-- Seeds de dbt (abreviaturas y rubros). Los alias a mano no se portan: en la web no se editan.
CREATE TABLE mila.abreviaturas (
  abreviatura text PRIMARY KEY,
  palabra     text NOT NULL
);
CREATE TABLE mila.rubros (
  rubro text PRIMARY KEY
);

-- Bronze ---------------------------------------------------------------------
-- Ventas tal como vinieron, todo como texto (mismo formato que bronze_ventas de dbt).

CREATE TABLE mila.ventas_crudas (
  user_id        uuid        NOT NULL,
  archivo_origen text        NOT NULL,
  fila           integer     NOT NULL,
  fecha          text,
  cliente        text,
  producto       text,
  cantidad       text,
  monto          text,
  fecha_ingesta  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, archivo_origen, fila)
);

-- Silver: lo que no llega a gold ---------------------------------------------

CREATE TABLE mila.rechazos (
  user_id        uuid        NOT NULL,
  archivo_origen text        NOT NULL,
  fila           integer     NOT NULL,
  fecha          text,
  cliente        text,
  producto       text,
  cantidad       text,
  monto          text,
  motivo         text        NOT NULL,
  fecha_ingesta  timestamptz NOT NULL,
  PRIMARY KEY (user_id, archivo_origen, fila)
);

CREATE TABLE mila.revision_nombres (
  user_id        uuid    NOT NULL,
  motivo         text    NOT NULL,
  nombre         text    NOT NULL,
  filas          integer NOT NULL,
  archivo_origen text    NOT NULL,
  primera_fila   integer NOT NULL,
  PRIMARY KEY (user_id, motivo, nombre)
);

-- Gold (mismas columnas y tipos que el contrato de dbt, más user_id) ---------

CREATE TABLE mila.metricas_cliente (
  user_id                   uuid    NOT NULL,
  cliente_id                text    NOT NULL,
  cliente                   text    NOT NULL,
  fecha_referencia          date    NOT NULL,
  primera_compra            date    NOT NULL,
  ultima_compra             date    NOT NULL,
  pedidos                   integer NOT NULL,
  frecuencia_habitual_dias  double precision,
  dias_sin_comprar          integer NOT NULL,
  atraso                    double precision,
  pedidos_ventana_actual    integer NOT NULL,
  pedidos_ventana_previa    integer NOT NULL,
  volumen_por_pedido_actual numeric(18, 3),
  volumen_por_pedido_previo numeric(18, 3),
  variacion_volumen         double precision,
  ultimos_pedidos_en_baja   boolean NOT NULL,
  productos_dejados         text,
  PRIMARY KEY (user_id, cliente_id)
);

CREATE TABLE mila.visitas_semana (
  user_id                  uuid    NOT NULL,
  prioridad                integer NOT NULL,
  cliente_id               text    NOT NULL,
  cliente                  text    NOT NULL,
  motivo                   text    NOT NULL,
  es_buena_noticia         boolean NOT NULL,
  fecha_referencia         date    NOT NULL,
  ultima_compra            date    NOT NULL,
  dias_sin_comprar         integer NOT NULL,
  frecuencia_habitual_dias double precision,
  variacion_volumen        double precision,
  ultimos_pedidos_en_baja  boolean NOT NULL,
  productos_dejados        text,
  PRIMARY KEY (user_id, prioridad),
  UNIQUE (user_id, cliente_id)
);

CREATE TABLE mila.clientes_perdidos (
  user_id                  uuid    NOT NULL,
  orden                    integer NOT NULL,
  cliente_id               text    NOT NULL,
  cliente                  text    NOT NULL,
  fecha_referencia         date    NOT NULL,
  ultima_compra            date    NOT NULL,
  dias_sin_comprar         integer NOT NULL,
  frecuencia_habitual_dias double precision NOT NULL,
  atraso                   double precision NOT NULL,
  pedidos                  integer NOT NULL,
  PRIMARY KEY (user_id, orden),
  UNIQUE (user_id, cliente_id)
);

CREATE TABLE mila.resumen_mes (
  user_id                          uuid    NOT NULL,
  mes                              date    NOT NULL,
  monto_total                      numeric(18, 2) NOT NULL,
  cantidad_total                   numeric(18, 3) NOT NULL,
  pedidos                          integer NOT NULL,
  clientes_activos                 integer NOT NULL,
  ticket_promedio                  numeric(18, 2) NOT NULL,
  dias_con_datos                   integer NOT NULL,
  mes_completo                     boolean NOT NULL,
  es_mes_actual                    boolean NOT NULL,
  variacion_monto_mes_anterior     double precision,
  monto_mes_anterior_mismo_periodo numeric(18, 2),
  variacion_mismo_periodo          double precision,
  PRIMARY KEY (user_id, mes)
);

CREATE TABLE mila.precios_producto (
  user_id                       uuid    NOT NULL,
  producto                      text    NOT NULL,
  mes                           date    NOT NULL,
  precio_promedio               numeric(18, 2) NOT NULL,
  precio_minimo                 numeric(18, 2) NOT NULL,
  precio_maximo                 numeric(18, 2) NOT NULL,
  cantidad_total                numeric(18, 3) NOT NULL,
  lineas                        integer NOT NULL,
  variacion_precio_mes_anterior double precision,
  PRIMARY KEY (user_id, producto, mes)
);

-- RLS ------------------------------------------------------------------------

ALTER TABLE mila.parametros_pipeline ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.abreviaturas        ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.rubros              ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.ventas_crudas       ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.rechazos            ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.revision_nombres    ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.metricas_cliente    ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.visitas_semana      ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.clientes_perdidos   ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.resumen_mes         ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.precios_producto    ENABLE ROW LEVEL SECURITY;

-- Lectura de lo calculado: las filas propias y las de la demo (para todos, sin escritura).
-- Las tools (funciones INVOKER del paso siguiente) eligen cuál según el modo.
-- Parámetros, seeds y ventas crudas no tienen políticas todavía: los usa la ingesta (Bloque 4).
CREATE POLICY rechazos_leer ON mila.rechazos FOR SELECT TO authenticated
  USING (user_id IN ((SELECT mila.usuario_actual()), (SELECT mila.usuario_demo())));
CREATE POLICY revision_nombres_leer ON mila.revision_nombres FOR SELECT TO authenticated
  USING (user_id IN ((SELECT mila.usuario_actual()), (SELECT mila.usuario_demo())));
CREATE POLICY metricas_cliente_leer ON mila.metricas_cliente FOR SELECT TO authenticated
  USING (user_id IN ((SELECT mila.usuario_actual()), (SELECT mila.usuario_demo())));
CREATE POLICY visitas_semana_leer ON mila.visitas_semana FOR SELECT TO authenticated
  USING (user_id IN ((SELECT mila.usuario_actual()), (SELECT mila.usuario_demo())));
CREATE POLICY clientes_perdidos_leer ON mila.clientes_perdidos FOR SELECT TO authenticated
  USING (user_id IN ((SELECT mila.usuario_actual()), (SELECT mila.usuario_demo())));
CREATE POLICY resumen_mes_leer ON mila.resumen_mes FOR SELECT TO authenticated
  USING (user_id IN ((SELECT mila.usuario_actual()), (SELECT mila.usuario_demo())));
CREATE POLICY precios_producto_leer ON mila.precios_producto FOR SELECT TO authenticated
  USING (user_id IN ((SELECT mila.usuario_actual()), (SELECT mila.usuario_demo())));

-- Permisos de tabla: authenticated solo lee lo calculado. Nadie escribe todavía
-- (la demo la carga postgres en esta migración; la ingesta de mila_escritor llega en el Bloque 4).
GRANT SELECT ON mila.rechazos, mila.revision_nombres, mila.metricas_cliente, mila.visitas_semana,
  mila.clientes_perdidos, mila.resumen_mes, mila.precios_producto TO authenticated;
