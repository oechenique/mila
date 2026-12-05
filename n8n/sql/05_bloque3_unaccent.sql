-- Bloque 3 · Extensión unaccent para normalizar nombres (sin acentos), como silver en DuckDB.
-- Se aplica una vez con query_database (MCP de Lovable), con aprobación del dueño del repo.
-- Va en el esquema extensions, nunca en public: public solo tiene funciones de Mila.
-- Las funciones con SET search_path = '' la llaman calificada: extensions.unaccent(...).

CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA extensions;
