# Contexto
Tu compañía ya tiene un sistema de gestión de inventario en producción: un backend en FastAPI con autenticación, un modelo relacional en Supabase, y una regla de negocio innegociable — el stock no se modifica directamente, solo a través de órdenes de entrada y salida trazables a un usuario. El sistema funciona. Pero el equipo de operaciones no tiene idea de qué está pasando dentro de él.

El equipo de gestión ha presentado un RFI al equipo de tecnología: quieren saber si el sistema puede generar información de negocio accionable — y no solo sobre el inventario, sino sobre cualquier parte de la aplicación que un usuario o un proceso interno toque. Tu tech lead te asignó la tarea de responder ese RFI con un Plan de Telemetría: un documento técnico que identifique, de la forma más exhaustiva posible, qué datos vale la pena capturar hoy — y cuáles podrían ser valiosos mañana, aunque hoy no tengas la pregunta de negocio exacta que resuelven — antes de escribir una sola línea de instrumentación.

📚 Conocimiento complementario — Qué hace valioso a un evento de telemetría
La telemetría no se genera solo por tenerla: se genera para responder preguntas que hoy no se pueden responder — o que probablemente se necesiten responder mañana. La diferencia entre un sistema de telemetría útil y uno que nadie mantiene es si cada evento existe por una razón.

La regla de oro: si no puedes completar esta frase, el evento no existe — "Capturamos [event_type] porque necesitamos saber [hipótesis], lo que nos permite tomar la decisión [decisión concreta]."

Tu `telemetria-BRIEFING.md` incluye un conjunto de métricas obligatorias — indicadores puntuales que tu compañía necesita medir desde ya. Estas se integran a tu plan como piso, no como techo: alrededor de ellas debes seguir identificando todas las oportunidades adicionales, técnicas y de negocio, que consideres valiosas.

Dos conceptos que necesitarás aplicar hoy:

Batch vs. stream: ¿el negocio necesita ver este dato en segundos (stream), o basta con procesarlo en lotes periódicos (batch)? La respuesta determina el diseño técnico del pipeline que construirás en los próximos días.
Event Envelope: la estructura estándar que todo evento debe seguir — un identificador único (eventId), timestamp ISO 8601 (timestamp), identificadores de sesión/usuario (sessionId, userId), tipo de evento con taxonomía consistente (event_type en formato entidad_acción, ej. order_submitted), versión de esquema (schemaVersion), un identificador de correlación (requestId para unir frontend–backend–logs), y el payload específico del evento (properties).
Tu tech lead te envió este mensaje:

"Llevamos semanas con el sistema de inventario corriendo y el equipo de operaciones empieza a preguntar cosas que no podemos responder: ¿cuántas órdenes de salida se registran por día? ¿Qué productos acumulan más errores de validación? ¿Hay usuarios intentando modificar el stock directamente y siendo rechazados por el sistema? ¿Cuándo se disparan más las alertas de stock mínimo?

Y no es solo el inventario. El backoffice tiene otras secciones que hoy son cajas negras: ¿cuántos intentos de login fallidos hay por día? ¿Qué secciones visitan más los operadores? ¿Hay flujos que se abandonan a la mitad? Cualquier parte de la aplicación que alguien —humano o proceso— toque es una oportunidad de dato.

Antes de instrumentar nada, necesito un documento de diseño. No te limites a un puñado de métricas de negocio: quiero el catálogo más completo que puedas construir, cubriendo tanto la salud técnica del sistema como las preguntas de negocio, incluso si hoy no sabemos exactamente para qué las vamos a usar. Ya te dejé en tu BRIEFING las métricas que necesitamos sí o sí desde ya — impleméntalas sin falta, y a partir de ahí, sigue explorando. No escribas código todavía — escribe el plan que el equipo va a implementar mañana."

El entregable es un Plan de Telemetría en Markdown más un archivo de esquema JSON. Lo revisamos el viernes."