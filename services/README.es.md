# Carpeta `services`

Esta carpeta contiene **todos los servicios backend** (APIs y workers en segundo plano) relacionados con la compañía para el proyecto transversal de AI Engineering.

## Receptor temporal de telemetría

La aplicación FastAPI expone `POST /telemetry/events` para verificar lotes del
backoffice. Valida el envelope estándar, registra el tamaño del lote y los
`event_type`, y responde `{ "received": N }`. Este stub no persiste eventos ni
valida las propiedades específicas de cada evento. La configuración
`TELEMETRY_ENDPOINT` se lee mediante los ajustes de la API para la futura
implementación de ingestión.

Cada subcarpeta dentro de `services/` debe corresponder a **un servicio concreto** (por ejemplo `admin-api`, `data-processor-worker`) e incluir su propia documentación técnica y funcional.

- **Propósito principal**: centralizar toda la lógica backend, APIs y consumidores de colas que dan soporte a los casos de uso de la compañía.
- **Recomendación**: documenta en este archivo (o en sub-READMEs) los servicios que vayas añadiendo, su objetivo, tecnología usada y cómo ejecutarlos.
