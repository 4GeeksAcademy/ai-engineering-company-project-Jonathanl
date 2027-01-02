# Carpeta `services`

Esta carpeta contiene **todos los servicios backend** (APIs y workers en segundo plano) relacionados con la compañía para el proyecto transversal de AI Engineering.

## Servicio canónico de telemetría (backend)

`services/api/telemetry_service.py` centraliza el envelope Pydantic, los
allowlists de propiedades de eventos y el procesamiento de lotes. El router
`services/api/routers/telemetry.py` es únicamente el adaptador HTTP de
`POST /telemetry/events`: requiere el usuario autenticado, ignora el `user_id`
del cliente y deriva ese campo de la identidad validada. Registra el tamaño del
lote y los `event_type`, y responde con `{ "received": N, "events": [...] }`.
La ingesta sigue siendo temporal y no persiste eventos. `TELEMETRY_ENDPOINT`
continúa disponible en la configuración para una fase futura.

Los emisores de `uis/backoffice` y `uis/talent-pipeline` no se modifican en esta
consolidación; mantienen sus propias colas y políticas cliente. Por ello, esta
implementación es canónica para validación y procesamiento backend, no un único
servicio de telemetría frontend. Ambos emisores deben mantener compatibilidad
con la autenticación y los schemas aceptados por el endpoint.

Cada subcarpeta dentro de `services/` debe corresponder a **un servicio concreto** (por ejemplo `admin-api`, `data-processor-worker`) e incluir su propia documentación técnica y funcional.

- **Propósito principal**: centralizar toda la lógica backend, APIs y consumidores de colas que dan soporte a los casos de uso de la compañía.
- **Recomendación**: documenta en este archivo (o en sub-READMEs) los servicios que vayas añadiendo, su objetivo, tecnología usada y cómo ejecutarlos.
