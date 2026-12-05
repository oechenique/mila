-- Bloque 2 · Borrar mis datos.
-- Borra al instante todo lo del usuario en mila: mensajes, conversaciones y perfil.
-- La cuenta de Auth (mail y nombre) no se toca: borrarla necesita la service_role.
-- En el Bloque 4 se suman acá las tablas de ventas, rechazos y las tipo gold.

-- mila_escritor puede borrar, solo filas propias.
CREATE POLICY mensajes_borrar ON mila.mensajes FOR DELETE
  TO mila_escritor USING (user_id = (SELECT mila.usuario_actual()));
CREATE POLICY conversaciones_borrar ON mila.conversaciones FOR DELETE
  TO mila_escritor USING (user_id = (SELECT mila.usuario_actual()));
CREATE POLICY perfiles_borrar ON mila.perfiles FOR DELETE
  TO mila_escritor USING (user_id = (SELECT mila.usuario_actual()));
GRANT DELETE ON mila.mensajes, mila.conversaciones, mila.perfiles TO mila_escritor;

CREATE FUNCTION public.borrar_mis_datos()
  RETURNS void
  LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = ''
AS $$
DECLARE
  v_uid uuid := mila.usuario_actual();
BEGIN
  IF v_uid IS NULL THEN
    RAISE EXCEPTION 'sin sesion' USING ERRCODE = '28000';
  END IF;
  DELETE FROM mila.mensajes       WHERE user_id = v_uid;
  DELETE FROM mila.conversaciones WHERE user_id = v_uid;
  DELETE FROM mila.perfiles       WHERE user_id = v_uid;
END;
$$;

REVOKE EXECUTE ON FUNCTION public.borrar_mis_datos() FROM PUBLIC, anon, authenticated;
GRANT  EXECUTE ON FUNCTION public.borrar_mis_datos() TO authenticated;

GRANT CREATE ON SCHEMA public TO mila_escritor;
ALTER FUNCTION public.borrar_mis_datos() OWNER TO mila_escritor;
REVOKE CREATE ON SCHEMA public FROM mila_escritor;
