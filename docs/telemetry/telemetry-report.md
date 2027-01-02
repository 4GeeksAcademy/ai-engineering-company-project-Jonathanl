# Reporte agregado de telemetría

## Endpoint

`GET /telemetry/report` requiere `Authorization: Bearer <token>`.

- `start` y `end` aceptan fechas ISO-8601 con zona horaria.
- El intervalo es semiabierto: `[start, end)`.
- Si se omiten, se usa la ventana de las últimas 24 horas.
- Se rechazan ventanas sin zona horaria, invertidas o mayores a 365 días.
- Todos los datos son agregados; no se devuelven `event_id`, `user_id`, `session_id`, ni filas individuales.

## Métricas

- `events`: eventos persistidos en la ventana; `events_by_type`: conteo separado por tipo.
- `inbound_orders`, `inbound_units` y `inbound_cost_by_currency` (EUR/USD).
- `outbound_orders` y `outbound_units`.
- `threshold_crossings` y `cost_variances`.
- `avg_api_latency_ms` y `max_api_latency_ms` para `api_latency_recorded`.
- `login_attempts`, `login_successes` y `login_failures`.
- `frontend_errors`: errores `error` o `fatal` reportados por el frontend.

## Preguntas que permite explorar

- ¿Qué volumen de entradas/salidas y costo de entrada por moneda se registró en el periodo?
- ¿Cuántos cruces de umbral de stock y avisos de variación de costos se emitieron?
- ¿Cuál fue la latencia API promedio/máxima y cuántos errores frontend críticos se reportaron?
- ¿Cuántos intentos de login fueron exitosos o fallidos?

## Límites de interpretación

El reporte cuenta eventos efectivamente almacenados; no acredita captura completa ni reemplaza las tablas transaccionales de inventario. El costo se separa por moneda y no se convierte. Latencia promedio/máxima no equivale a percentiles ni a SLO. El reporte depende de que el emisor haya enviado los eventos y de que la fila se haya persistido.

Una muestra de respuesta con datos reales debe generarse contra el entorno conectado y con autorización; las pruebas automatizadas usan datos simulados y no deben presentarse como evidencia de Supabase.
