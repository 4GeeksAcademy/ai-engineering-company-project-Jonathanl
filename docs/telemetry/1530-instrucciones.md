# 💻 Qué Necesitas Hacer

## Fase 1 — Tabla de almacenamiento en Supabase

- Crea la tabla `telemetry_events` en Supabase con la siguiente estructura:
- Mapea cada `TelemetryEvent` de la API a una fila de la tabla con este contrato:
- Crea los tres índices que hacen la tabla consultable a escala: en `timestamp`, en `event_type`, y un índice GIN en `tags` para búsquedas dentro del JSONB.
- Confirma que la tabla no tiene lógica de UPDATE o DELETE — los eventos de telemetría son inmutables una vez registrados.

---

## Fase 2 — Endpoint real en FastAPI

- Reemplaza el stub `POST /telemetry/events` con la implementación completa. El endpoint real debe:
  - Aceptar el mismo envelope que el stub: `{ "events": [...] }` — parsea la lista de forma laxa; no declares `events: list[TelemetryEvent]` como tipo del body de FastAPI (ver validación parcial más arriba)
  - Validar cada evento crudo individualmente con `TelemetryEvent.model_validate(...)` — el mismo modelo de la fase anterior, sin modificarlo
  - Rechazar individualmente los eventos que no cumplan el contrato, sin cancelar el lote — los eventos válidos del mismo lote se persisten igual
  - Insertar los eventos válidos en `telemetry_events` en una única operación de bulk insert
  - Devolver `{ "received": N, "stored": M, "rejected": R }` donde N es el total recibido, M el persistido, y R el rechazado

- Verifica que la respuesta del endpoint real sea compatible con el frontend existente — el `TelemetryService` solo mira el código de estado y la respuesta.

---

## Fase 3 — Verificación end-to-end

- Con el endpoint real activo, usa el backoffice para generar eventos reales: registra al menos una orden de entrada y una de salida en el módulo de inventario, y genera al menos un evento técnico (un error, un login fallido, etc.).
- Consulta directamente la tabla `telemetry_events` en Supabase y confirma que los eventos aparecen con los campos correctos — especialmente `event_type`, `timestamp` y `tags`.
- Prueba el comportamiento de rechazo: envía manualmente (con curl o tu cliente HTTP preferido) un lote que mezcle eventos válidos e inválidos y verifica que la respuesta refleje correctamente `stored` y `rejected`.

---

# ✅ Qué Vamos a Evaluar

- La tabla `telemetry_events` existe en Supabase con las ocho columnas, los tres índices, y sin lógica de UPDATE/DELETE.
- El endpoint `POST /telemetry/events` hace bulk insert y devuelve `{ "received", "stored", "rejected" }`.
- Los eventos inválidos se rechazan individualmente sin cancelar el lote — los válidos se persisten (validación por evento con `model_validate`, no un body tipado `list[TelemetryEvent]` que devolvería `422` para todo el lote).
- El modelo Pydantic `TelemetryEvent` no fue modificado desde el proyecto anterior — se reutiliza tal cual.
- El frontend no cambió ni una línea — la sustitución stub → real es completamente transparente.
- Los eventos aparecen en `telemetry_events` con `event_type`, `timestamp` y `tags` correctamente poblados, tanto para eventos técnicos como de negocio.
- El `tags` guardado preserva los allowlists de propiedades y las dimensiones específicas del BRIEFING documentadas en `telemetry-plan.md`.
- El insert es una sola operación por lote, no un INSERT por evento.