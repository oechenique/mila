-- Bloque 2 · Datos fijos: límites y respuestas de la demo.
-- El resumen de la semana es el mensaje del lunes que arma src/agente/lunes.py con los datos
-- de ejemplo y fecha de referencia 30/11/2026 (data/cache/lunes-2026-11-30.json).

INSERT INTO mila.parametros (clave, valor) VALUES
  ('mensaje_max_caracteres', 1000),
  ('rate_limit_por_minuto', 10),
  ('rate_limit_por_dia', 200);

INSERT INTO mila.demo_respuestas (clave, texto) VALUES
('resumen_semana', $txt$Esta semana te recomiendo 3 visitas:
1. **Almacén Don Juan** 🔴 Te compraba todas las semanas y hace 5 semanas que no te pide nada. Antes de cortar dejó de llevar Leche entera 1L y Yogur bebible 1L. Es tu cliente más en riesgo. Pasá vos, no el preventista.
2. **Autoservicio Los Hermanos** 🟠 Hace 3 semanas que no compra, cuando lo normal es cada 10 días. Un llamado alcanza.
3. **Kiosco La Esquina** 🟡 Te sigue comprando, pero 23% menos que antes. Dejó de llevar Gaseosa cola 2,25L. Preguntale si se lo está comprando a otro.
Y una buena: **Despensa Marta** te está comprando 29% más. Es buena candidata para ofrecerle productos nuevos.
Aparte, un cliente que ya perdiste: **Autoservicio El Trébol** no te compra hace 3 meses (te compraba cada 13 días).
¿Querés que veamos en detalle cómo viene Almacén Don Juan?$txt$),
('sin_respuesta', $txt$Por ahora en la demo te muestro tu resumen de la semana. Muy pronto vas a poder preguntarme lo que quieras sobre estas ventas.$txt$);
