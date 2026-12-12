
## Contexto

Cada evento de tu catálogo — obligatorio o identificado por ti — debe capturarse en el momento exacto en que ocurre en el backoffice, acumularse en una cola local, y enviarse al backend en lotes — nunca de a uno. Para verificar que los eventos llegan correctamente, también vas a crear un endpoint receptor mínimo en FastAPI: todavía no persiste nada, solo valida el formato y responde 200. La persistencia real en base de datos es trabajo de la Fase 3.

"Quiero ver eventos fluyendo antes de construir la capa de almacenamiento. Crea el TelemetryService en el backoffice e instrumenta, como mínimo, todas las métricas obligatorias de `telemetry-nexova-BRIEFING.es.md` y tantas del resto de tu catálogo como te alcance el día, priorizando cubrir distintas categorías (técnicas y de negocio) antes que profundizar en una sola.
Para verificar que el payload llega bien, agrega un endpoint stub en el backend — valida el formato y devuelve 200, sin escribir en base de datos todavía.
Una cosa importante: configura la URL del endpoint como variable de entorno desde el inicio. En la siguiente fase vamos a reemplazar el stub por la implementación real y el frontend no debería necesitar ningún cambio.
No quiero tracking disperso en cada componente. Todo pasa por una única función track() — nada más."

## Conocimiento complementario — Cómo funciona el sistema de captura

El servicio de captura del frontend no dispara una llamada HTTP por cada evento — eso generaría cientos de requests por minuto en una aplicación activa y saturaría el backend. El patrón correcto tiene tres mecanismos trabajando juntos:
Cola local + batch: los eventos se acumulan en memoria como un arreglo. Cada N segundos, o cuando la cola llega a un tamaño máximo, el servicio envía el lote completo en un solo request (events: []). El timestamp de cada evento es el momento de captura, no el momento de envío.

Flush confiable con sendBeacon: cuando el usuario cierra la pestaña o navega fuera, el navegador cancela los requests HTTP en curso. navigator.sendBeacon resuelve esto — envía el lote pendiente de forma asíncrona y confiable incluso cuando la página se está destruyendo.

Reintentos con backoff: si la red falla, el servicio reintenta con espera exponencial. Si sigue fallando después de N intentos, descarta el lote — los datos de telemetría no son críticos y no deben bloquear la aplicación.

El endpoint como variable de entorno: en entornos reales, los equipos de frontend y backend trabajan en paralelo. El frontend apunta a NEXT_PUBLIC_TELEMETRY_ENDPOINT — hoy esa variable apunta al stub; mañana apuntará al endpoint real con persistencia. El frontend no cambia.

La separación perfil/uso: los datos del usuario (nombre, rol, preferencias) son estado persistente que vive en la base de datos principal. Los datos de uso son eventos append-only que van a telemetría. Nunca mezcles ambos.