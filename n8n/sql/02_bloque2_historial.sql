-- Bloque 2 · Funciones del historial (public, llamadas por la API de datos con el token del usuario).
-- Lecturas: SECURITY INVOKER (corren como authenticated, con RLS).
-- Escrituras: SECURITY DEFINER con dueño mila_escritor (sin BYPASSRLS, RLS sigue aplicando).
-- El usuario sale de mila.usuario_actual() (el "sub" del token). Ninguna función lo recibe como parámetro.
-- Cada función: REVOKE EXECUTE FROM PUBLIC, anon, authenticated y después el GRANT justo.

-- mi_perfil: nombre (de los metadatos de Auth) y modo elegido. modo null = primer ingreso.
CREATE FUNCTION public.mi_perfil()
  RETURNS TABLE (nombre text, modo text)
  LANGUAGE sql STABLE SECURITY INVOKER SET search_path = ''
AS $$
  SELECT nullif(btrim((SELECT auth.jwt()) -> 'user_metadata' ->> 'nombre'), ''),
         (SELECT p.modo FROM mila.perfiles p WHERE p.user_id = (SELECT mila.usuario_actual()))
$$;

-- mi_historial: los últimos mensajes de la conversación del modo, del más viejo al más nuevo.
CREATE FUNCTION public.mi_historial(p_modo text, p_limite integer DEFAULT 50)
  RETURNS TABLE (rol text, texto text, creado timestamptz)
  LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path = ''
AS $$
#variable_conflict use_column
BEGIN
  IF p_modo IS NULL OR p_modo NOT IN ('demo', 'mis_datos') THEN
    RAISE EXCEPTION 'modo invalido' USING ERRCODE = '22023';
  END IF;
  IF p_limite IS NULL OR p_limite NOT BETWEEN 1 AND 200 THEN
    RAISE EXCEPTION 'limite invalido' USING ERRCODE = '22023';
  END IF;

  RETURN QUERY
    SELECT u.rol, u.texto, u.creado
    FROM (
      SELECT m.rol, m.texto, m.creado, m.id
      FROM mila.mensajes m
      JOIN mila.conversaciones c ON c.id = m.conversacion_id
      WHERE c.user_id = (SELECT mila.usuario_actual()) AND c.modo = p_modo
      ORDER BY m.creado DESC, m.id DESC
      LIMIT p_limite
    ) u
    ORDER BY u.creado, u.id;
END;
$$;

-- elegir_modo: guarda el modo y abre su conversación. En la demo, la primera vez llega el resumen de la semana.
CREATE FUNCTION public.elegir_modo(p_modo text)
  RETURNS void
  LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = ''
AS $$
DECLARE
  v_uid  uuid := mila.usuario_actual();
  v_conv uuid;
BEGIN
  IF v_uid IS NULL THEN
    RAISE EXCEPTION 'sin sesion' USING ERRCODE = '28000';
  END IF;
  IF p_modo IS NULL OR p_modo NOT IN ('demo', 'mis_datos') THEN
    RAISE EXCEPTION 'modo invalido' USING ERRCODE = '22023';
  END IF;

  INSERT INTO mila.perfiles (user_id, modo) VALUES (v_uid, p_modo)
    ON CONFLICT (user_id) DO UPDATE SET modo = excluded.modo;
  INSERT INTO mila.conversaciones (user_id, modo) VALUES (v_uid, p_modo)
    ON CONFLICT (user_id, modo) DO NOTHING;

  SELECT c.id INTO v_conv FROM mila.conversaciones c
  WHERE c.user_id = v_uid AND c.modo = p_modo;

  IF p_modo = 'demo' AND NOT EXISTS (SELECT 1 FROM mila.mensajes m WHERE m.conversacion_id = v_conv) THEN
    INSERT INTO mila.mensajes (conversacion_id, user_id, rol, texto)
    SELECT v_conv, v_uid, 'mila', d.texto FROM mila.demo_respuestas d WHERE d.clave = 'resumen_semana';
  END IF;
END;
$$;

-- enviar_mensaje_demo: guarda el mensaje del usuario y la respuesta fija de la demo. Devuelve los dos.
CREATE FUNCTION public.enviar_mensaje_demo(p_texto text)
  RETURNS TABLE (rol text, texto text, creado timestamptz)
  LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = ''
AS $$
#variable_conflict use_column
DECLARE
  v_uid       uuid := mila.usuario_actual();
  v_texto     text := btrim(p_texto);
  v_conv      uuid;
  v_max       integer;
  v_por_min   integer;
  v_por_dia   integer;
BEGIN
  IF v_uid IS NULL THEN
    RAISE EXCEPTION 'sin sesion' USING ERRCODE = '28000';
  END IF;

  SELECT max(valor) FILTER (WHERE clave = 'mensaje_max_caracteres'),
         max(valor) FILTER (WHERE clave = 'rate_limit_por_minuto'),
         max(valor) FILTER (WHERE clave = 'rate_limit_por_dia')
    INTO v_max, v_por_min, v_por_dia
  FROM mila.parametros;
  IF v_max IS NULL OR v_por_min IS NULL OR v_por_dia IS NULL THEN
    RAISE EXCEPTION 'configuracion incompleta' USING ERRCODE = '55000';
  END IF;

  IF v_texto IS NULL OR char_length(v_texto) = 0 OR char_length(v_texto) > v_max THEN
    RAISE EXCEPTION 'mensaje invalido' USING ERRCODE = '22023';
  END IF;

  IF (SELECT count(*) FROM mila.mensajes m
      WHERE m.user_id = v_uid AND m.rol = 'usuario' AND m.creado > now() - interval '1 minute') >= v_por_min
  OR (SELECT count(*) FROM mila.mensajes m
      WHERE m.user_id = v_uid AND m.rol = 'usuario' AND m.creado > now() - interval '1 day') >= v_por_dia THEN
    RAISE EXCEPTION 'demasiados mensajes' USING ERRCODE = '54000';
  END IF;

  SELECT c.id INTO v_conv FROM mila.conversaciones c
  WHERE c.user_id = v_uid AND c.modo = 'demo';
  IF v_conv IS NULL THEN
    RAISE EXCEPTION 'sin conversacion' USING ERRCODE = 'P0002';
  END IF;

  INSERT INTO mila.mensajes (conversacion_id, user_id, rol, texto)
    VALUES (v_conv, v_uid, 'usuario', v_texto)
    RETURNING mensajes.rol, mensajes.texto, mensajes.creado INTO rol, texto, creado;
  RETURN NEXT;

  INSERT INTO mila.mensajes (conversacion_id, user_id, rol, texto)
    SELECT v_conv, v_uid, 'mila', d.texto FROM mila.demo_respuestas d WHERE d.clave = 'sin_respuesta'
    RETURNING mensajes.rol, mensajes.texto, mensajes.creado INTO rol, texto, creado;
  RETURN NEXT;
END;
$$;

-- Permisos: nadie ejecuta por defecto; solo authenticated, explícito.
REVOKE EXECUTE ON FUNCTION public.mi_perfil()                  FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.mi_historial(text, integer)  FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.elegir_modo(text)            FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.enviar_mensaje_demo(text)    FROM PUBLIC, anon, authenticated;
GRANT  EXECUTE ON FUNCTION public.mi_perfil()                  TO authenticated;
GRANT  EXECUTE ON FUNCTION public.mi_historial(text, integer)  TO authenticated;
GRANT  EXECUTE ON FUNCTION public.elegir_modo(text)            TO authenticated;
GRANT  EXECUTE ON FUNCTION public.enviar_mensaje_demo(text)    TO authenticated;

-- Dueño de las que escriben: mila_escritor. Para cambiar el dueño, el rol nuevo necesita
-- CREATE en public: se le da y se le saca en la misma transacción.
GRANT CREATE ON SCHEMA public TO mila_escritor;
ALTER FUNCTION public.elegir_modo(text)         OWNER TO mila_escritor;
ALTER FUNCTION public.enviar_mensaje_demo(text) OWNER TO mila_escritor;
REVOKE CREATE ON SCHEMA public FROM mila_escritor;
