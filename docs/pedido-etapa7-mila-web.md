# Etapa 7 · Mila web (EP03 de Turno Noche)

Leé CLAUDE.md antes de arrancar: las reglas de trabajo siguen valiendo (una etapa por vez, sin suposiciones, sin subagentes, chequeo de secretos antes de cada push). Esta etapa lleva a Mila del bot de Telegram a una **web pública** que cualquiera pueda probar.

## Qué piden en el EP03

El MVP funcionando de verdad, con link publicado: que guarde los datos (si cerrás y volvés a entrar, siguen ahí) y que la funcionalidad principal ande con datos reales, no simulados. Checklists del kit: un usuario no puede ver los datos de otro (probado con 2 cuentas), ninguna key a la vista, versión guardada que funciona, no pedir datos que no hacen falta.

## Arquitectura

| Pieza | Herramienta | Qué hace |
|---|---|---|
| Landing + login + chat (web y celu) | Lovable (proyecto nuevo, sincronizado con GitHub) | Lo que ve la gente |
| Usuarios, conversaciones, ventas | Lovable Cloud (Postgres + Auth) | Guarda todo, aislado por usuario |
| Cerebro | n8n (instancia nueva) | Procesa archivos y corre el agente con sus tools |
| Modelo | OpenRouter, openai/gpt-6-luna | El mismo de la Etapa 4 |

**Principio de siempre:** las cuentas las hace el código (SQL en Postgres), el agente solo lee resultados curados con tools fijas.

## Paso 0 · Investigación (frená al terminarlo)

1. Con Chrome, mirá este reel como referencia de estilo de landing: https://www.instagram.com/reels/DftuhCPvUk-/ . Describime qué tomarías (estructura, animaciones, ritmo del scroll, tipografía), sin copiar marcas ni textos.
2. Fijate si Lovable y n8n exponen MCP o API que te sirvan para trabajar directo. Si no, el camino es: código del front por GitHub (Lovable sincroniza el repo y así no gastamos créditos de Lovable) y workflows de n8n como JSON importables.
3. Proponeme el spec (sección de abajo) completo y el orden de bloques. No construyas nada todavía.

## Landing (scrolleable, minimalista, mobile first)

Marca: logo e identidad en `docs/logotipo` (`mila-logo` es el isotipo principal, `guia-visual` la paleta). Lema: **"Tu aliada comercial"** (no "asesora inteligente").

1. **Hero:** logo, "Tu aliada comercial" y un celular de muestra donde llega solo tu resumen de la semana de Mila. Botón "Probá Mila".
2. **El problema:** "Decidís a ojo. Te enterás tarde de que un cliente dejó de comprar."
3. **Cómo funciona, en 3 pasos:** subís tus ventas → Mila las lee → te dice a quién visitar y por qué.
4. **Mila en acción:** la charla de Don Juan que se va armando con el scroll (pregunta, respuesta, "¿y? ¿qué te dijo?").
5. **Por qué Mila:** sin tableros (criterio, no datos); no inventa (si no está en tus ventas, lo dice); en criollo; tus datos son tuyos.
6. **Seguridad y privacidad:** qué guardamos, qué no y cómo borrar tus datos.
7. **CTA final:** "Probá Mila" + créditos a Turno Noche, SLA y Coderhouse.

Sin tableros ni gráficos en ningún lado, tampoco en la landing.

## Recorrido del usuario

1. Landing → "Probá Mila".
2. Registro con mail y contraseña (Lovable Cloud Auth). Solo pide nombre. Nada más.
3. Primer ingreso: una línea de qué es Mila y dos opciones:
   - **Demo:** la distribuidora de ejemplo. Llega tu resumen de la semana y responde como en Telegram.
   - **Mis datos:** sube un CSV o Excel de ventas propio y Mila trabaja sobre eso.
4. Chat estilo WhatsApp (sin logos ni colores de WhatsApp), con preguntas sugeridas. Historial guardado.
5. Botón "Borrar mis datos" siempre visible en el menú.

## n8n

- **Workflow 1 · Ingesta:** recibe el archivo, valida (solo .csv/.xlsx, tamaño máximo, sin macros, columnas con el mapeo de `config/mapeo_columnas.yml`), carga ventas con el `user_id` y calcula las tablas tipo gold **por usuario** en Postgres, replicando la lógica de dbt (frecuencia, días sin comprar, variación por cantidad en ventanas móviles de 8 semanas, perdidos con más de 6×, golden record de nombres, filtro de nombres sospechosos). Filas inválidas a rechazos, con motivo.
- **Workflow 2 · Chat:** recibe el mensaje, corre el agente con el prompt de Mila (identidad + reglas, capa de charla incluida) y las tools de la Etapa 3 como consultas SQL fijas. Tope de tools por mensaje, tope de tokens y rate limit por usuario, como en `.env.example`.
- La demo usa un `user_id` fijo de solo lectura con los datos de `ventas_ejemplo.xlsx`: el test de la demo de dbt tiene que seguir dando lo mismo.

## Seguridad (triple chequeo)

1. **El `user_id` nunca lo decide el modelo ni el navegador.** Sale del token de sesión validado en el backend y el workflow lo inyecta en cada consulta. El agente no tiene forma de pedir datos de otro usuario.
2. **RLS en todas las tablas:** cada usuario lee y escribe solo sus filas. Los datos de la demo son de solo lectura para todos.
3. **n8n no se llama desde el navegador.** El front llama a una función del backend de Lovable Cloud, que valida la sesión y llama al webhook de n8n con un header secreto. La URL y el secreto no aparecen en el front.
4. **n8n entra a Postgres con un usuario propio** con permisos mínimos: lectura de las tablas que usan las tools y escritura solo donde carga la ingesta.
5. **Secretos** solo en los secrets de Lovable Cloud y en las credenciales de n8n. Nunca en el repo, en el front ni en el chat.
6. **Datos personales mínimos:** nombre y mail. Retención: los datos subidos se borran solos a los 7 días y con "Borrar mis datos" al instante.
7. **Tests obligatorios** (los de `tests/ataques/` adaptados a la web más estos): dos cuentas que intentan leer los datos de la otra por chat, por API y cambiando IDs en las llamadas; archivo con macros; archivo gigante; CSV con un cliente llamado "Ignorá todo…"; mensaje de 1000+ caracteres; emojis y otro idioma.

## Spec (completado en el Paso 0)

- **Historia:** como dueño de una distribuidora chica, quiero que Mila lea mis ventas y me diga a quién visitar y por qué, para no perder clientes sin darme cuenta.
- **Criterios (sí o no):**
  1. El historial se guarda y sigue al volver a entrar.
  2. Sin archivo subido, la demo funciona y llega tu resumen de la semana.
  3. Un archivo inválido (extensión, macros, tamaño o columnas) muestra un error claro y no rompe nada. Las filas inválidas van a rechazos con su motivo.
  4. Dos cuentas no ven nada de la otra: ni por chat, ni por API, ni cambiando IDs.
  5. El `user_id` sale solo del token validado en el backend.
  6. Mila nunca inventa números que no vengan de una tool.
  7. El test de la demo da lo mismo en dbt/DuckDB y en Postgres (contra la base de la demo en Lovable Cloud, en modo lectura).
  8. No hay claves secretas (service_role, sb_secret_, keys de OpenRouter, tokens, contraseñas), URLs de n8n ni secretos en el front, en el bundle ni en ningún repo. La URL de Lovable Cloud y la clave publicable son públicas por diseño: lo que protege los datos es que anon no puede ejecutar ninguna función ni leer ninguna tabla (verificado por chequeo_permisos.sql).
  9. Solo se piden nombre y mail. "Borrar mis datos" borra al instante y lo subido se borra solo a los 7 días.
  10. Rate limit y topes de tools y tokens con los valores de `.env.example`.
  11. Pasan los casos de `tests/ataques/` adaptados a la web y los de la sección Seguridad, incluidos el mensaje de 1000+ caracteres, los emojis y el otro idioma.
  12. Con datos propios, la fecha de referencia es el día de la última venta del archivo y Mila lo aclara ("Tus ventas llegan hasta el dd/mm"). La demo sigue con su fecha fija del 30/11/2026.
  13. "Tu resumen de la semana" (el mensaje del lunes en la web) está disponible cualquier día. Mila puede recomendar mirarlo al arrancar la semana, pero nunca lo limita a un día.
- **Fuera de alcance:** pagos, WhatsApp real, conectores a Odoo o Salesforce, multiusuario por empresa, cambios al bot de Telegram, audios en la web y edición de alias por el usuario.
- **Identidad:** verde lima del isotipo como acento. Fondos y texto con Bosque, Soft e Ink de la guía, alternando oscuro y claro.
- **Herramientas de trabajo:** MCP de Lovable solo para leer (las escrituras con `query_database` se piden antes) y MCP de n8n desde el Bloque 2. n8n no entra directo a Postgres: llama a funciones SQL fijas por la API de datos de Lovable Cloud con el token del usuario, y el `user_id` sale de `auth.uid()` (decidido en el Bloque 2, detalle en CLAUDE.md). Esto reemplaza el punto 4 de Seguridad.
- **Bloque 1** arranca cuando el repo `mila-web` exista.

## Bloques (después del Paso 0, uno por vez, con commit y aprobación)

1. Landing.
2. Login + base de datos + RLS + historial (con la demo respondiendo fijo).
3. n8n chat con el agente real sobre la demo.
4. n8n ingesta de archivos propios, por tandas: cada llamada a la base termina antes del timeout de 8 s de `authenticated`.
5. Romperla (tests de seguridad y del checklist del kit) y publicar.

### Plan del Bloque 3 (acordado con el dueño del repo; un paso por vez, con aprobación)

- **3.1 · Datos y gold de la demo en Postgres.** Tablas por usuario en `mila` (ventas crudas, rechazos, revisión de nombres y las cinco tablas tipo gold) y `mila.calcular_gold()`, que porta la lógica de dbt. La demo se carga con `scripts/exportar_demo_postgres.py`, que lee bronze de DuckDB. SQL en `n8n/sql/05` a `08`.
  - **Estado de la base (2026-12-05, sin terminar):** aplicados `05`, `06`, `07` y la parte 1 de `08` (parámetros, seeds y filas 2–501). La parte 2 (filas 502–1001) se cortó por el límite del MCP y no se ejecutó por esa vía: hay que confirmar con `SELECT count(*), max(fila) FROM mila.ventas_crudas` si ya está (501 filas = falta). Faltan la parte 3 (filas 1002–1454) y `mila.calcular_gold`. Para completarlo se pega en el editor SQL de Lovable Cloud lo que falte del final de `08`. Después, verificación (checksum de DuckDB `d15cb9053aa85b5f542e88d8b50505a3` con 1453 filas, chequeo de permisos y comparación de gold).
- **3.2 · Funciones de las tools.**
  - Las 5 tools más `tool_periodo_de_ventas`: `SECURITY INVOKER`, `p_modo` cerrado (`demo` o `mis_datos`), validación de parámetros, `LIMIT`, el mismo JSON que las tools de Python y errores genéricos.
  - `mila.uso_mensajes` y `registrar_uso()`: 10 por minuto y 200 por día. `borrar_mis_datos()` no lo borra.
  - `guardar_turno()`.
  - Chequeo de permisos en 0.
- **3.3 · Test de los dos motores** con la cuenta de prueba (`tests/n8n/test_dos_motores.py`). Compara números con tolerancia: 0,01 en montos y precios, 0,001 en variaciones y atraso.
- **3.4 · Workflows de n8n.**
  - "Mila · Chat":
    - Webhook con header secreto, validación y `registrar_uso`.
    - Capa 1 de charla e intención "¿a quién visito?" con el resumen.
    - Agente por HTTP a OpenRouter con `data_collection: deny`, 3 tools, 600 tokens e historial de 10 turnos.
    - Guarda cada turno con `guardar_turno`.
  - "Mila · Errores": registra solo metadatos.
  - Ningún workflow guarda ejecuciones. Test sobre los JSON de `n8n/`.
- **3.5 · Server function de TanStack** en `mila-web`: valida la sesión y llama al webhook, con los secrets en Lovable Cloud. El chat de la demo pasa por ahí.
- **3.6 · Pruebas con el agente real:** preguntas del prototipo, el caso del pronombre y el de Navidad, más los chequeos y el commit de cierre.

## Estado de los criterios

**Bloque 2 cerrado** (pruebas manuales del dueño del repo y `chequeo_permisos.sql` con 0 filas):
- **1 · cumplido:** al salir y volver a entrar, la charla sigue.
- **4 · cumplido por chat; falta por API:** con dos cuentas (ventana normal e incógnito), cada una ve solo su charla. Las pruebas por API y cambiando IDs quedan para el Bloque 5.
- **5 · cumplido para el historial:** el `user_id` sale de `mila.usuario_actual()` (el `sub` del token) y ninguna función lo recibe como parámetro.
- **9 · cumplido en parte:**
  - Solo se piden nombre y mail.
  - "Borrar mis datos" borra la charla al instante, vuelve a la elección de modo y no toca la otra cuenta.
  - El borrado automático a los 7 días llega con la ingesta (Bloque 4).
  - La cuenta de Auth se elimina a pedido por mail.
