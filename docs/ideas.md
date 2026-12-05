# Ideas

Cosas para mejorar que aparecen mientras se trabaja. No se implementan sin aprobación.

- **`cliente_id` estable con veto (Etapa 2):** si aparece un cliente nuevo con la misma clave y otro rubro (por ejemplo "Kiosco Don Juan"), el veto le cambia el `cliente_id` a "Almacén Don Juan", porque el hash pasa a incluir el rubro. Si algo guarda ese id afuera (el mensaje del lunes, por ejemplo), conviene fijarlo.
- **Mensaje del lunes automático (Etapa 5):** hoy se pide con `/lunes`. Mandarlo solo los lunes a la mañana necesita el JobQueue de python-telegram-bot (extra `job-queue`, suma APScheduler).
- **Subir el Excel por Telegram (Etapa 5):** CLAUDE.md define las reglas de archivos subidos (solo `.xlsx`/`.csv`, tamaño máximo, sin macros), pero ninguna etapa pide recibirlos por el bot. Hoy se cargan en `data/landing/` a mano.
- **Ráfagas e historial en memoria (Etapa 5):** se pierden al reiniciar el bot. Alcanza para un solo proceso; con más de uno haría falta guardarlos afuera.
- **Logos en el cierre de la landing (Etapa 7, para el final):** reemplazar los nombres de SLA y Coderhouse del cierre por sus logos oficiales.
