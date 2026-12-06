# ✅ Qué Necesitas Hacer

## Fase 1 — Catálogo exhaustivo de oportunidades de datos

- Revisa tu empresa `telemetria-BRIEFING.md` e identifica las métricas obligatorias que tu compañía requiere desde ya. Estas son un piso, no un techo; deben estar en tu plan real.
- Mapea el flujo de gestión de inventario de tu aplicación: desde que un usuario autenticado accede al sistema hasta que completa una orden de entrada o salida. Identifica al menos 5 puntos de instrumentación en ese flujo, incluyendo intentos directos de modificar stock (que el sistema rechaza), validaciones fallidas y activaciones de umbral mínimo.
- Explora, sin limitarte a un número mínimo, otras secciones del backoffice que también puedan aportar datos valiosos: autenticación (intentos de login, sesiones expiradas, fallo de credenciales), rendimiento (tiempo de respuesta de API, latencia de carga, errores de frontend o backend) y navegación (qué secciones visitan más los operadores, qué flujos se abandonan). El objetivo es un catálogo amplio, no una lista mínima cumplida por trámite.
- Para cada oportunidad identificada, completa la frase: "Capturamos `[event_type]` porque necesitamos saber `[hipótesis]`, lo que nos permite tomar la decisión `[decision]`". Si no puedes completar, descarta el punto.
- Clasifica cada evento útil y crítico en dos grupos: obligatorio (viene de tu BRIEFING y oportunidad identificada) y propuesto (lo viste al equipo o viabilidad de que es mínimo y debe explorarse).

> ⚠️ IMPORTANTE: Las métricas obligatorias, entidades e identificadores de tu plan deben coincidir exactamente con lo que especifica tu empresa `BRIEFING.md`. Además, aunque tu empresa requiera algunas oportunidades adicionales, sea amplio y esté fundamentado. Un plan que solo cubra el mínimo obligatorio, sin explorar el resto de la aplicación, no será aceptado.

---

## Fase 2 — Diseño del Event Envelope

- Define el Event Envelope estándar que usará tu compañía: los campos obligatorios que todo evento debe incluir (`event_id`, `timestamp` en ISO8601, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId` para correlación y `properties` para payload específico).
- Diseña el esquema completo de todas las métricas obligatorias de tu BRIEFING, más al menos 8 eventos adicionales de tu catálogo, cubriendo al menos 3 categorías distintas (por ejemplo: negocio/inventario, autenticación, rendimiento, errores, navegación). Cada `event_type` debe seguir la taxonomía `entidad_accion` con verbos consistentes (ej. `inbound_order_created`, `stock_threshold_triggered`, `direct_stock_edit_rejected`, `api_session_expired`, `api_latency_recorded`).
- Para cada evento, define un allowlist de propiedades: una lista explícita de las claves permitidas. Nada fuera del allowlist debe incluirse. Esto previene accidentalmente datos sensibles.
- Para cada evento, especifica:
  - `event_type`
  - descripción
  - properties (nombre, tipo, obligatorio/opcional, descripción)
  - si contiene datos sensibles o PII
  - en cuyo caso documenta cómo se minimiza o sanitiza antes de emitirse
- Exporta los esquemas al archivo `event-schemas.json` con una estructura validable (puedes usar JSON Schema draft-07 o una estructura personalizada documentada).

---

## Fase 3 — Estrategia de entrega

- Para cada evento diseñado, decide y justifica si debe procesarse como stream (tiempo real) o batch (lotes periódicos). La justificación debe basarse en la urgencia de la decisión que alimenta o en la necesidad operativa de detectarlo rápido, no en preferencia técnica.
- Documenta la estrategia de throttle/debounce para eventos de alta frecuencia (si existen en tu diseño).
- Escribe una sección de riesgos y exclusiones en el plan: eventos que consideraste y descartaste, y por qué; datos que no se van a capturar por razones de privacidad o costo.

---

# ✅ Qué Vamos a Evaluar

- Todas las métricas obligatorias de empresa `telemetria-BRIEFING.md` están presentes y correctamente identificadas en el plan.
- El plan cubre tanto oportunidades técnicas (errores, rendimiento, autenticación, navegación) como de negocio; el enfoque es amplio y no está limitado a un número mínimo cumplido por trámite.
- Cada evento tiene una hipótesis y una decisión de negocio u operativa que lo justifica; no hay eventos "por si acaso".
- El Event Envelope es consistente en todos los eventos y contiene al menos: `event_id`, `timestamp` (ISO8601), `session_id`, `user_id`, `event_type` en formato entidad_accion, `schemaVersion`, `requestId` y `properties`.
- Cada evento tiene un allowlist de propiedades documentado; solo claves explícitamente permitidas.
- El archivo `event-schemas.json` es válido y consistente con el plan en Markdown.
- La decisión stream/batch está justificada por urgencia de negocio u operación, no por preferencia técnica.
- Los ocho sensibles o PII están identificados y documentados con estrategia de minimización o sanitización.
- La sección de riesgos y exclusiones demuestra pensamiento crítico: los eventos descartados tienen una razón.
- El plan es lo suficientemente preciso como para que otro desarrollador lo implemente sin necesitar aclaraciones.

---

# 📦 Cómo Entregar

1. Asegúrate de que los archivos `docs/telemetry/telemetry-plan.md` y `docs/telemetry/event-schemas.json` estén en tu copia.
2. Crea un Pull Request contra la rama principal del monorepo con el título: `docs: telemetry design plan`.
3. En la descripción del PR, incluye:
   - El número total de eventos diseñados y cuántos son obligatorios (del BRIEFING) vs. identificados por ti.
   - La categoría donde tuviste mayor actividad (inventario, autenticación, rendimiento, navegación, etc.).
   - Una oración explicando la decisión de diseño más difícil que tomaste.