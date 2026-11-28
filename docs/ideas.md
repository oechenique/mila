# Ideas

Cosas para mejorar que aparecen mientras se trabaja. No se implementan sin aprobación.

- **`cliente_id` estable con veto (Etapa 2):** si aparece un cliente nuevo con la misma clave y otro rubro (por ejemplo "Kiosco Don Juan"), el veto le cambia el `cliente_id` a "Almacén Don Juan", porque el hash pasa a incluir el rubro. Si algo guarda ese id afuera (el mensaje del lunes, por ejemplo), conviene fijarlo.
