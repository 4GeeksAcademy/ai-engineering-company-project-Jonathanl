# ✅ Qué Necesitas Hacer

## Fase 1 — Endpoint stub en FastAPI

> ⚠️ Este endpoint es temporal y solo para verificación. Su único propósito es dejarte comprobar que el payload llega con el formato correcto. En la Fase 3 (siguiente proyecto) lo reemplazarás por la implementación real con validación completa y persistencia en Supabase.

- Crea el endpoint `POST /telemetry/events` en el backend, en su propio router dentro de `/services`. Por ahora debe:
  - Aceptar un body con la forma `{ "events": [...] }`
  - Registrar en log la cantidad de eventos recibida y el `event_type` de cada uno
  - Responder `200 OK` con `{ "received": N }` donde N es la cantidad de eventos del lote

- Define el modelo Pydantic `TelemetryEvent` con los campos estándar del envelope de tu plan (`event_id`, `timestamp`, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId`, `properties`). Este modelo se reutilizará sin cambios en la Fase 3; defínelo bien desde ahora.

- Lee la URL del endpoint desde la variable de entorno `TELEMETRY_ENDPOINT` en el backend, aunque todavía no la uses para redirigir tráfico. Establece el patrón desde el inicio.

---

## Fase 2 — Telemetry Service en el frontend

- Crea `uis/backoffice/src/services/telemetry.ts` (o equivalente) con las siguientes responsabilidades:
  - Cola local: acumular eventos en memoria en un arreglo interno
  - Batch + debounce: enviar la cola a `NEXT_PUBLIC_TELEMETRY_ENDPOINT` cada 10 segundos o cuando llegue a 20 eventos, lo que ocurra primero
  - Flush confiable: usar `navigator.sendBeacon` en el evento `visibilitychange` para garantizar que los eventos pendientes se envíen al cerrar o esconder la pestaña

- Reintentos con backoff: si el envío falla, reintentar hasta 3 veces con espera exponencial antes de descartar el lote

- El servicio debe poder automáticamente crear cada evento:
  - `eventId` (UUID generado al capturar)
  - `sessionId` (generado al abrir y reutilizado en memoria de sesión)
  - `userId` (de la sesión autenticada)
  - `timestamp` en ISO 8601 al momento de la captura
  - `schemaVersion` desde una constante compartida, y
  - `requestId` para correlación

- Los componentes que llamen a `track()` no deben pasar estos campos manualmente

- Expón una única función pública:
  - `track(eventType: string, properties: Record<string, unknown>): void`

- El argumento `eventType` se convertirá en campo `event_type` del envelope. Todo el tracking del backoffice pasa por esta función; nunca por `fetch` o APIs directas.

---

## Fase 3 — Instrumentación amplia: técnica y de negocio

- Instrumenta, sin excepción, todas las métricas obligatorias de tu empresa  `telemetry-nexova-BRIEFING.es.md` (a través del flujo aprobado).

- Instrumenta un piso técnico transversal que aplique a cualquier parte de la aplicación y no solo al inventario:
  - Errores de frontend no capturados (`window.onerror`, `unhandledrejection`, o Error Boundaries)
  - Al menos una métrica de rendimiento (tiempo de carga de página o latencia de una llamada a API relevante)
  - Visita de página / navegación (`pageview`) en al menos las secciones principales del backoffice

- Instrumenta el resto de eventos de negocio de tu plan que priorizaste (inventario u otros flujos de tu compañía), respetando el allowlist de propiedades definido para cada evento en `event-schemas.json`.

- Verifica en la DevTools del navegador (pestaña Network) que los lotes llegan al endpoint stub con el formato correcto y que el backend responde `200`.

> ⚠️ IMPORTANTE: Los valores de `event_type` y las claves de `properties` deben coincidir con tus esquemas aprobados en la Fase 1, fundamentados en tu empresa `telemetry-nexova-BRIEFING.es`. Copiar nombres de eventos genéricos desde README en lugar de tu plan no será aceptado.

---

# ✅ Qué Vamos a Evaluar

- El endpoint stub `POST /telemetry/events` existe, acepta arreglos con el modelo `TelemetryEvent` y devuelve `{ "received": N }`.
- El modelo Pydantic `TelemetryEvent` refleja el envelope estándar de la Fase 1 con todos sus campos.
- La URL del endpoint se lee desde `NEXT_PUBLIC_TELEMETRY_ENDPOINT`; no está hardcodeada.
- El backend declara `TELEMETRY_ENDPOINT` en su configuración de entorno para establecer el patrón desde el inicio.
- El `TelemetryService` implementa cola local, batch+debounce (10s / 20 eventos), flush con `sendBeacon` y reintentos con backoff.
- El servicio genera `eventId`, `sessionId`, `userId`, `timestamp`, `schemaVersion` y `requestId` automáticamente; el componente que llama a `track()` no los pasa manualmente.
- No hay llamadas directas a `fetch` o XHR para telemetría fuera de `TelemetryService`.
- Todas las métricas obligatorias del `BRIEFING` están instrumentadas.
- El flujo técnico transversal (errores, rendimiento, navegación) está instrumentado, no solo el flujo de inventario.
- Los eventos instrumentados usan `event_type` y allowlists de propiedades del plan del estudiante, fundamentados en `telemetry-nexova-BRIEFING.es`; no placeholders genéricos de este README.
- No hay PII (email, nombre, contraseña) en ningún evento enviado.
- La pestaña Network de DevTools muestra lotes llegando al endpoint con el formato correcto y respuesta 200.

---

# 📦 Cómo Entregar

1. Asegúrate de que los cambios estén en tu copia: endpoint stub en `services/` y `TelemetryService` + instrumentación en `uis/backoffice/`.
2. Crea un Pull Request contra la rama principal del monorepo con el título: `docs: telemetry event capture`.
3. En la descripción del PR, incluye:
   - La lista de eventos instrumentados, marcando cuáles son obligatorios y por ti, y qué componente o hook captura cada uno.
   - Una captura de DevTools mostrando un lote de eventos llegando al stub con respuesta 200.
   - Si implementaste la actividad adicional (Web Vitals / autenticación).