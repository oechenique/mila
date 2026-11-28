# Mila

> Tu aliada comercial por chat. Para dueños de distribuidoras chicas.
> Sin tableros: no te doy datos, te doy criterio.

Proyecto nacido en **[#TurnoNoche](https://turno-noche.slatv.live/)**, el curso en vivo de [SLA](https://x.com/slatv_) y [Coderhouse](https://x.com/coderhouse) para llevar una idea a un producto real con IA.

**Prototipo:** [mila-comercial.lovable.app](https://mila-comercial.lovable.app/)

---

## El problema

Los dueños de distribuidoras chicas deciden a ojo. Tienen las ventas en un Excel o en el sistema de facturación, pero no tienen tiempo ni ganas de mirar tableros. Se enteran tarde de que un cliente dejó de comprar.

Evidencia: charla con el dueño de una distribuidora B2B. La demo con tablero no le gustó ("como leer el informe del IPC"). Pidió storytelling y algo que se mantenga en el tiempo.

## La solución

Expertise as a service: Mila lee las ventas del negocio y habla con el dueño por chat, en criollo.

- **Todos los lunes:** a quién visitar esta semana y por qué.
- **Cuando quiera:** el dueño pregunta ("¿y Juan por qué dejó de comprar?", "¿cómo vendo más que el mes pasado?") y Mila responde con sus datos. También por audio.

## Arquitectura

**Las cuentas las hace el pipeline. La IA las transforma en criterio.**

```
Excel / CSV ─► landing ─► bronze ─► silver ─► gold ─► tools ─► Mila (LLM) ─► Telegram
                          └──────── dbt + DuckDB ────────┘   read-only     ▲      │
                                                                           └──────┘
                                                                     texto y audios
```

El agente nunca calcula ni toca datos crudos: consulta tablas curadas a través de tools acotadas. Así cada respuesta es trazable, barata y no inventa.

### De lo liviano a lo nuclear

La misma arquitectura escala sin reescribir: cambia el motor, no el diseño.

| Capa | Hoy (MVP) | Mañana (escala) |
|---|---|---|
| Ingesta | Excel / CSV | Conectores a Odoo, Salesforce, facturación |
| Almacenamiento | DuckDB | Iceberg |
| Transformación | dbt-duckdb (bronze → silver → gold) | El mismo dbt, otro motor |
| Orquestación | Un comando | Airflow |
| Agente | OpenRouter + tools | MCP compartido entre agentes |
| Canal | Telegram | WhatsApp Business |
| Deploy | docker-compose | Lo que necesite cada cliente |

## Seguridad y guardrails

Mila se diseña asumiendo que alguien va a intentar romperla:

- **Mínimo privilegio:** el agente solo accede a tablas gold, en modo lectura, a través de tools parametrizadas. Sin SQL libre, sin archivos, sin red.
- **Prompt injection:** todo lo que viene de los datos se trata como dato, nunca como instrucción. Hay tests de ataque obligatorios.
- **No inventa:** si un dato no está, lo dice.
- **Costo controlado:** tope de tools y tokens por mensaje, rate limit por usuario, límite de duración de audios.
- **Privacidad:** allowlist de usuarios, logs sin contenido de mensajes, nunca datos reales en el repo.

El detalle completo está en [CLAUDE.md](CLAUDE.md), que también define las reglas con las que se construye este proyecto con IA.

## Roadmap

### Turno Noche
- [x] **EP01 · Idea / Problema:** Product Sentence publicada en X.
- [x] **EP02 · MVP:** prototipo navegable en Lovable, probado con usuarios.
- [ ] **EP03 · Build:** etapas 0 a 6 de [CLAUDE.md](CLAUDE.md): datos de ejemplo, pipeline, tools, agente, bot de Telegram y demo.
- [ ] **EP04 · Story / Distribution:** primeros usuarios.
- [ ] **EP05 · Launch / Demo Day.**

### Después
- Conectores a CRM y facturación (Odoo, Salesforce).
- WhatsApp Business.
- Iceberg + Airflow para muchos clientes y fuentes.
- Detección de anomalías en compras y stock.

## Agradecimientos

A **[SLA](https://x.com/slatv_)** y **[Coderhouse](https://x.com/coderhouse)** por Turno Noche. A los profes [@facundozurdo](https://x.com/facundozurdo) y [@svfonx](https://x.com/svfonx) por la revisión y el feedback.

---

Hecho por [Gastón Echenique](https://x.com/GastonEchenique)
