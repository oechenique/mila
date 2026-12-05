-- Bloque 2 · Esquema mila, rol de escritura, tablas del historial y RLS.
-- Se aplica una vez con query_database (MCP de Lovable), con aprobación del dueño del repo.
-- Reglas: todo dato de usuario vive en mila (no expuesto por la API de datos);
-- public solo tiene funciones. Ver CLAUDE.md, Etapa 7.

-- Rol dueño de las funciones que escriben: sin login y sin saltear RLS.
CREATE ROLE mila_escritor NOLOGIN NOINHERIT NOBYPASSRLS;
-- postgres tiene que poder asumirlo para dejarlo como dueño de las funciones.
GRANT mila_escritor TO postgres WITH INHERIT FALSE, SET TRUE;

CREATE SCHEMA mila;
REVOKE ALL ON SCHEMA mila FROM PUBLIC;
GRANT USAGE ON SCHEMA mila TO authenticated, mila_escritor;

-- Usuario de la sesión: el "sub" del token validado por la API de datos.
-- Misma lógica que auth.uid(). Existe porque mila_escritor no tiene USAGE
-- sobre el esquema auth y postgres no se lo puede dar.
CREATE FUNCTION mila.usuario_actual() RETURNS uuid
  LANGUAGE sql STABLE SET search_path = ''
AS $$
  SELECT nullif(
    coalesce(
      nullif(current_setting('request.jwt.claim.sub', true), ''),
      nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub'
    ), ''
  )::uuid
$$;
REVOKE ALL ON FUNCTION mila.usuario_actual() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION mila.usuario_actual() TO authenticated, mila_escritor;

-- Tablas -------------------------------------------------------------------

CREATE TABLE mila.perfiles (
  user_id uuid PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
  modo    text CHECK (modo IN ('demo', 'mis_datos')),
  creado  timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE mila.perfiles IS 'Modo elegido por el usuario. El nombre vive en los metadatos de Auth (clave "nombre").';

CREATE TABLE mila.conversaciones (
  id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
  modo    text NOT NULL CHECK (modo IN ('demo', 'mis_datos')),
  creada  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, modo),
  UNIQUE (id, user_id)
);
COMMENT ON TABLE mila.conversaciones IS 'Una conversación por usuario y modo.';

CREATE TABLE mila.mensajes (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversacion_id uuid NOT NULL,
  user_id         uuid NOT NULL REFERENCES auth.users (id) ON DELETE CASCADE,
  rol             text NOT NULL CHECK (rol IN ('usuario', 'mila')),
  texto           text NOT NULL CHECK (char_length(texto) BETWEEN 1 AND 4000),
  creado          timestamptz NOT NULL DEFAULT clock_timestamp(),
  -- El mensaje y su conversación son del mismo usuario.
  FOREIGN KEY (conversacion_id, user_id)
    REFERENCES mila.conversaciones (id, user_id) ON DELETE CASCADE
);
CREATE INDEX mensajes_conversacion_creado ON mila.mensajes (conversacion_id, creado);
CREATE INDEX mensajes_usuario_creado ON mila.mensajes (user_id, creado);

CREATE TABLE mila.demo_respuestas (
  clave text PRIMARY KEY CHECK (clave IN ('resumen_semana', 'sin_respuesta')),
  texto text NOT NULL
);
COMMENT ON TABLE mila.demo_respuestas IS 'Respuestas fijas de la demo en el Bloque 2. Iguales para todos, solo lectura.';

CREATE TABLE mila.parametros (
  clave text PRIMARY KEY CHECK (clave IN ('mensaje_max_caracteres', 'rate_limit_por_minuto', 'rate_limit_por_dia')),
  valor integer NOT NULL CHECK (valor > 0)
);
COMMENT ON TABLE mila.parametros IS 'Límites que usan las funciones. Valores iguales a los de .env.example.';

-- RLS ----------------------------------------------------------------------

ALTER TABLE mila.perfiles        ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.conversaciones  ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.mensajes        ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.demo_respuestas ENABLE ROW LEVEL SECURITY;
ALTER TABLE mila.parametros      ENABLE ROW LEVEL SECURITY;

-- Lectura: cada usuario solo sus filas (funciones INVOKER y mila_escritor).
CREATE POLICY perfiles_leer ON mila.perfiles FOR SELECT
  TO authenticated, mila_escritor USING (user_id = (SELECT mila.usuario_actual()));
CREATE POLICY conversaciones_leer ON mila.conversaciones FOR SELECT
  TO authenticated, mila_escritor USING (user_id = (SELECT mila.usuario_actual()));
CREATE POLICY mensajes_leer ON mila.mensajes FOR SELECT
  TO authenticated, mila_escritor USING (user_id = (SELECT mila.usuario_actual()));

-- Escritura: solo mila_escritor (dueño de las funciones que escriben), solo filas propias.
CREATE POLICY perfiles_crear ON mila.perfiles FOR INSERT
  TO mila_escritor WITH CHECK (user_id = (SELECT mila.usuario_actual()));
CREATE POLICY perfiles_cambiar ON mila.perfiles FOR UPDATE
  TO mila_escritor USING (user_id = (SELECT mila.usuario_actual()))
  WITH CHECK (user_id = (SELECT mila.usuario_actual()));
CREATE POLICY conversaciones_crear ON mila.conversaciones FOR INSERT
  TO mila_escritor WITH CHECK (user_id = (SELECT mila.usuario_actual()));
CREATE POLICY mensajes_crear ON mila.mensajes FOR INSERT
  TO mila_escritor WITH CHECK (user_id = (SELECT mila.usuario_actual()));

-- Demo y parámetros: lectura para todos los que los usan, sin escritura.
CREATE POLICY demo_leer ON mila.demo_respuestas FOR SELECT
  TO authenticated, mila_escritor USING (true);
CREATE POLICY parametros_leer ON mila.parametros FOR SELECT
  TO mila_escritor USING (true);

-- Permisos de tabla ----------------------------------------------------------
-- authenticated solo lee (por las funciones INVOKER). Nadie más que mila_escritor escribe.

GRANT SELECT ON mila.perfiles, mila.conversaciones, mila.mensajes, mila.demo_respuestas TO authenticated;
GRANT SELECT, INSERT, UPDATE ON mila.perfiles TO mila_escritor;
GRANT SELECT, INSERT ON mila.conversaciones, mila.mensajes TO mila_escritor;
GRANT SELECT ON mila.demo_respuestas, mila.parametros TO mila_escritor;
