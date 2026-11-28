# Ideas

Cosas para mejorar que aparecen mientras se trabaja. No se implementan sin aprobación.

- **Test de los casos del ejemplo (Etapa 2):** hoy los casos esperados de `visitas_semana` se verifican a mano. Un test singular de dbt, activable con una var solo para los datos de ejemplo, lo dejaría automático.
- **`cliente_id` estable con veto (Etapa 2):** si aparece un cliente nuevo con la misma clave y otro rubro (por ejemplo "Kiosco Don Juan"), el veto le cambia el `cliente_id` a "Almacén Don Juan", porque el hash pasa a incluir el rubro. Si algo guarda ese id afuera (el mensaje del lunes, por ejemplo), conviene fijarlo.
