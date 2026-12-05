-- Chequeo de permisos de Mila en Lovable Cloud. Solo lectura.
-- Devuelve 0 filas si está todo bien y una fila por problema.
-- Se corre antes de cerrar cada bloque: es criterio de hecho (CLAUDE.md, Etapa 7).

WITH extension_objs AS (
  SELECT objid FROM pg_depend WHERE deptype = 'e'
),
problemas AS (
  -- 1. Funciones de public ejecutables por anon o PUBLIC.
  SELECT 'funcion de public ejecutable por anon o PUBLIC' AS problema,
         p.oid::regprocedure::text AS objeto
  FROM pg_proc p
  WHERE p.pronamespace = 'public'::regnamespace
    AND p.oid NOT IN (SELECT objid FROM extension_objs)
    AND (has_function_privilege('anon', p.oid, 'EXECUTE')
         OR has_function_privilege('public', p.oid, 'EXECUTE'))

  UNION ALL
  -- 2. Tablas de mila sin RLS.
  SELECT 'tabla de mila sin RLS', c.oid::regclass::text
  FROM pg_class c
  WHERE c.relnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'mila')
    AND c.relkind IN ('r', 'p')
    AND NOT c.relrowsecurity

  UNION ALL
  -- 3. Tablas de mila con escritura directa para authenticated o anon (tabla o columna).
  SELECT 'tabla de mila con escritura directa para ' || r.rol, c.oid::regclass::text
  FROM pg_class c
  CROSS JOIN (VALUES ('authenticated'), ('anon')) AS r (rol)
  WHERE c.relnamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'mila')
    AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
    AND (has_table_privilege(r.rol, c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE')
         OR has_any_column_privilege(r.rol, c.oid, 'INSERT, UPDATE'))

  UNION ALL
  -- 4. Objetos en public que no son funciones (tablas, vistas, secuencias, tipos propios).
  SELECT 'objeto en public que no es funcion (relkind ' || c.relkind::text || ')', c.oid::regclass::text
  FROM pg_class c
  WHERE c.relnamespace = 'public'::regnamespace
    AND c.oid NOT IN (SELECT objid FROM extension_objs)

  UNION ALL
  SELECT 'tipo en public que no es de una tabla (typtype ' || t.typtype::text || ')', t.oid::regtype::text
  FROM pg_type t
  WHERE t.typnamespace = 'public'::regnamespace
    AND t.typtype IN ('d', 'e', 'r', 'm')
    AND t.oid NOT IN (SELECT objid FROM extension_objs)
)
SELECT problema, objeto FROM problemas ORDER BY problema, objeto;
