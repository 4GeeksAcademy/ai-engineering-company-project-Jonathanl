# Plan de telemetría — inventario

Este documento define los eventos obligatorios de inventario del briefing. Se agregará un evento por vez; los contratos deben permitir agregación por oficina y programa y no deben incluir nombres ni otros datos personales de candidatos, clientes o consultores.

Los eventos adicionales documentados al final amplían el alcance inicial. Sus contratos no sustituyen los cinco eventos obligatorios ni implican que la captura esté ya implementada.

## `inbound_order_created`

### Propósito

- **Disparador:** registrar una llegada de material formativo o de incorporación desde un proveedor. Emitir el evento únicamente después de que la entrada se haya persistido correctamente; no emitirlo por intentos fallidos.
- **Hipótesis:** medir cuánto material se compra o produce, para qué programa y con qué costo.
- **Decisión habilitada:** planificar la producción de material según la demanda esperada de matrículas.
- **Consumo:** capturar el evento al confirmar la entrada. Los agregados para planificación pueden procesarse en lotes periódicos (batch); conservar el timestamp del evento para poder analizar tendencias temporales.
- **Granularidad:** un evento por entrada de producto persistida (línea de entrada), con `quantity` correspondiente a esa línea. Si una orden contiene varios productos, emitir un evento por línea y compartir el identificador de orden.

### Contrato

El envelope estándar incluye `event_id`, `timestamp` ISO 8601, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId` y `properties`. `event_type` debe ser exactamente `inbound_order_created`. El JSON Schema y un ejemplo con identificadores ficticios están en [`inbound_order_created.json`](./inbound_order_created.json).

`properties` contiene como mínimo los campos requeridos por el briefing: `office`, `product_id`, `product_category`, `programme_id`, `quantity` y `currency`. Para responder la hipótesis de costo y poder comparar el historial del mismo proveedor/material, el contrato propuesto también incluye `order_id`, `supplier_id`, `unit_cost` y `total_cost`. Los costos son importes decimales no negativos en la moneda de la oficina; no se convierten monedas en telemetría. `supplier_id` es un identificador estable, no el nombre del proveedor.

### Privacidad y calidad

- No incluir nombres de candidatos, clientes o consultores ni datos de destinatarios. No enviar el campo `supplier` de texto libre que actualmente acepta la API; usar un identificador opaco de proveedor.
- `quantity` debe ser un entero positivo; costes, números no negativos; `office` y `currency` deben corresponderse: Valencia/EUR, Miami/USD.
- `event_id` identifica de forma única la emisión. `order_id` permite deduplicar/reconciliar la entrada. Reintentos de entrega del mismo evento deben conservar su `event_id`.
- El registro de usuario puede usar el identificador interno (`user_id`) exigido por el envelope; nunca debe incluir el nombre del usuario.

### Brecha respecto al modelo actual

La ruta actual `POST /inventory/orders/inbound` persiste una entrada (`AssetEntry`) con `asset_id`, `quantity`, `supplier` textual, `office`, `created_at` y `user_uuid`. El modelo consultado no muestra `programme_id`, las categorías del briefing ni campos de costo, y no expone un ID estable de proveedor. Por tanto, el schema describe el **contrato objetivo de telemetría**, no campos que la API ya garantice. Antes de instrumentar en producción, habrá que definir el mapeo de `asset_id` a `product_id`/categoría/programa y cómo se obtienen los costos y `supplier_id`; no inventar ni inferir esos valores. La telemetría no debe afirmar que el evento está completo hasta resolver el mapeo.

## `outbound_order_created`

### Propósito

- **Disparador:** registrar la entrega de un kit o certificado a un cliente, candidato, consultor o agente. Emitir el evento únicamente después de que la salida se haya persistido correctamente; no emitirlo por intentos fallidos ni por rechazos de stock insuficiente.
- **Hipótesis:** identificar qué programas consumen más material y a qué ritmo.
- **Decisión habilitada:** anticipar necesidades de reposición antes de una ola grande de matrículas.
- **Consumo:** registrar la emisión en el momento de confirmar la salida para mantener información actualizada; reportes de consumo y planificación pueden agregarse en batch por día/semana.
- **Granularidad:** un evento por producto/línea de salida persistida; `quantity` indica unidades de esa línea. Para una orden con varias líneas, emitir uno por línea y compartir `order_id`.

### Contrato

El envelope estándar se mantiene igual: `event_id`, `timestamp` ISO 8601, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId` y `properties`. El nombre debe ser exactamente `outbound_order_created`. El JSON Schema con ejemplo ficticio está en [`outbound_order_created.json`](./outbound_order_created.json).

`properties` incluye los campos mínimos del briefing: `office`, `product_id`, `product_category`, `programme_id`, `quantity` y `currency`. Se añade `order_id` para identificar/reconciliar la salida y `delivery_type` para distinguir asignación de consumo, equivalente a los tipos actualmente permitidos (`allocation`/`consumption`) en la API. No se captura `assigned_to`, ya que puede contener un nombre o identificador personal.

### Privacidad y calidad

- Nunca incluir nombres ni identificadores de candidatos, clientes, consultores o agentes en `properties`. Se mide la demanda de material agregada por programa, no quién recibió la entrega.
- `quantity` debe ser entero positivo; `office` solo `valencia` o `miami`; `currency` debe corresponder a la oficina (EUR/USD, respectivamente).
- Emitir una sola vez por salida persistida; reintentos de publicación conservan `event_id`. `order_id` vincula las líneas de una misma orden.
- El envelope puede usar el identificador interno del usuario que registró la operación; no incluir nombres.

### Brecha respecto al modelo actual

La ruta actual `POST /inventory/orders/outbound` persiste `AssetExit` con `asset_id`, `quantity`, `exit_type`, `assigned_to`, `office`, `created_at` y `user_uuid`; valida stock suficiente y luego confirma la salida. El modelo consultado no muestra `programme_id`, las categorías del briefing ni una moneda, y representa el producto como `asset_id`. El contrato es objetivo, no una afirmación de que esos datos están disponibles: antes de instrumentar, definir el mapeo a `product_id`/categoría/programa y la moneda basada en oficina. No copiar `assigned_to` al evento.

## `stock_threshold_triggered`

### Propósito

- **Disparador:** emitir cuando el stock de un producto cruza de un valor igual o superior al mínimo configurado a un valor estrictamente inferior, como resultado de una salida confirmada. No emitir por una salida fallida ni repetidamente en cada consulta mientras el stock continúe debajo del mínimo.
- **Hipótesis:** medir con qué frecuencia un programa se queda con material por debajo de su nivel mínimo.
- **Decisión habilitada:** ajustar el umbral mínimo o acelerar la reimpresión/reproducción del material.
- **Consumo:** captura inmediata al confirmar el cambio de stock para que el equipo pueda actuar; conteos y tendencias se agregan por día/semana en batch.
- **Granularidad:** un evento por cruce descendente de umbral y producto. Un nuevo evento solo procede después de que el stock se recupere hasta el mínimo o por encima y vuelva a cruzarlo hacia abajo.

### Contrato

El envelope estándar se mantiene: `event_id`, `timestamp` ISO 8601, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId` y `properties`. El nombre es exactamente `stock_threshold_triggered`; el JSON Schema y el ejemplo ficticio están en [`stock_threshold_triggered.json`](./stock_threshold_triggered.json).

`properties` contiene los seis campos mínimos del briefing: `office`, `product_id`, `product_category`, `programme_id`, `quantity` y `currency`. Para hacer interpretable y auditable la alerta, se define `quantity` como el stock resultante (posterior a la salida), y se añaden `stock_before`, `minimum_stock` y `triggering_order_id`. `stock_before` debe ser igual o mayor al mínimo y `quantity` estrictamente menor. La oficina y moneda deben corresponder (Valencia/EUR, Miami/USD); no se convierte moneda.

### Privacidad y calidad

- No incluir destinatarios, nombres ni identificadores de candidatos, clientes, consultores o agentes.
- Registrar el stock y umbral como enteros no negativos; `minimum_stock` debe ser mayor que cero y `quantity < minimum_stock <= stock_before`.
- Crear el evento usando el estado confirmado de la transacción de salida. Mantener estable `event_id` durante reintentos y usar `triggering_order_id` para trazar el movimiento sin identificar al destinatario.
- No inferir una alerta a partir de una lectura periódica del inventario: debe observarse el cruce descendente, para evitar duplicados.

### Brecha respecto al modelo actual

El inventario actual calcula stock como entradas menos salidas, pero en los modelos y rutas revisados no aparece un campo/configuración de stock mínimo ni una emisión basada en cruce. Por eso no es posible afirmar ahora mismo cuándo se dispara este evento ni completar `minimum_stock`. Antes de instrumentar, definir dónde reside el umbral, cómo se actualiza de forma consistente con la salida confirmada y mapear `asset_id` a `product_id`, categoría y programa; tampoco se ve una moneda en el modelo. El schema describe el contrato objetivo, no una capacidad existente.

## `direct_stock_edit_rejected`

### Propósito

- **Disparador:** registrar cada intento autenticado de cambiar el stock de un producto fuera de una orden de entrada o salida cuando el sistema lo rechaza por la regla de control de trazabilidad. No registrar como este evento errores no relacionados con una modificación directa.
- **Hipótesis:** medir si el personal intenta eludir el control de trazabilidad del material.
- **Decisión habilitada:** reforzar capacitación o revisar permisos en la oficina donde se concentren los intentos.
- **Consumo:** capturar el rechazo de inmediato para seguimiento operativo/seguridad; agregar tendencias por día/semana en batch.
- **Granularidad:** un evento por intento rechazado. No agrupar antes de la captura, para conservar la frecuencia real.

### Contrato

El envelope estándar incluye `event_id`, `timestamp` ISO 8601, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId` y `properties`; el nombre es exactamente `direct_stock_edit_rejected`. El JSON Schema y el ejemplo ficticio están en [`direct_stock_edit_rejected.json`](./direct_stock_edit_rejected.json).

`properties` contiene los seis campos mínimos del briefing: `office`, `product_id`, `product_category`, `programme_id`, `quantity` y `currency`. Para que la métrica explique el intento sin confundirlo con un cambio aplicado, `quantity` representa el stock que la solicitud intentó establecer (valor solicitado), no el stock final; se añade `stock_before` y un `rejection_reason` de código fijo `direct_edit_not_allowed`. Ambos valores de stock son enteros no negativos. La moneda se incluye porque el briefing la exige para todos los eventos de inventario, aunque no se usa para valorar este intento; debe corresponder a la oficina.

### Privacidad y calidad

- No capturar el cuerpo bruto de la petición, nombres, datos del objetivo de la modificación ni ningún identificador de candidato, cliente o consultor.
- Usar el `user_id` interno/pseudónimo del envelope para atribuir el intento; nunca un nombre. Evitar IP y user-agent en `properties` salvo una necesidad y política de privacidad aprobadas por separado.
- `quantity` significa valor solicitado y no cantidad entregada; `stock_before` representa el valor vigente conocido al momento del rechazo. Ninguno implica que el stock haya sido modificado.
- Un evento por rechazo; proteger la ingestión frente a abuso (límites de tasa en el pipeline) sin descartar silenciosamente eventos de seguridad.

### Brecha respecto al modelo actual

En las rutas de inventario revisadas no aparece una operación de edición directa de stock: el stock se calcula a partir de entradas y salidas, y los cambios de inventario se registran por órdenes. Tampoco se observa una ruta que devuelva específicamente este rechazo. Por tanto, el evento describe el comportamiento requerido por la regla de negocio, no un rechazo que hoy pueda instrumentarse en el código inspeccionado. Antes de implementarlo, identificar el punto de control que detectará y rechazará intentos directos, y definir cómo resolver producto/programa/categoría y moneda a partir del recurso solicitado. Si la API no recibe un `quantity` objetivo interpretable, no inventarlo: definir un campo alternativo en el contrato tras revisar la petición real.

## `kit_cost_variance_detected`

### Propósito

- **Disparador:** cuando el costo unitario de una línea de entrada confirmada varía más allá del umbral aprobado respecto del histórico del mismo producto y proveedor. La alerta se evalúa tras registrar la orden para que represente un costo real confirmado, no una cotización o intento fallido.
- **Hipótesis:** detectar incrementos anómalos de costo del proveedor para un material.
- **Decisión habilitada:** alertar a responsables de formación y dirección para renegociar o buscar un proveedor alternativo.
- **Consumo:** calcular la comparación al confirmar la entrada y emitir la alerta de inmediato; analizar tendencias y agregados en batch.
- **Granularidad:** una alerta por línea confirmada que supera el umbral. No emitir repetidamente por reintentos del mismo evento/orden.

### Regla de comparación

El briefing da como ejemplo un umbral del 10%, pero no fija una política definitiva ni el cálculo histórico. Para hacer el contrato operativo se propone, pendiente de aprobación, comparar el costo unitario actual con el promedio histórico del mismo `product_id` y `supplier_id` dentro de la misma oficina y moneda. La variación porcentual se calcula como `(current_unit_cost - historical_unit_cost) / historical_unit_cost * 100`; emitir cuando su valor absoluto supera el umbral configurado. No comparar monedas diferentes ni convertirlas. Si no existe historial válido o el costo histórico es cero, no emitir esta alerta y registrar la falta de baseline por un mecanismo técnico separado.

### Contrato

El envelope estándar incluye `event_id`, `timestamp` ISO 8601, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId` y `properties`. El nombre debe ser exactamente `kit_cost_variance_detected`; el JSON Schema y un ejemplo ficticio están en [`kit_cost_variance_detected.json`](./kit_cost_variance_detected.json).

`properties` incluye los seis campos mínimos del briefing (`office`, `product_id`, `product_category`, `programme_id`, `quantity`, `currency`) y los identificadores/campos necesarios para explicar la comparación: `order_id`, `supplier_id`, `unit_cost`, `historical_unit_cost`, `variance_percent` y `threshold_percent`. Los costos actuales e históricos están expresados en la moneda local de la oficina. No se incluye el nombre del proveedor.

### Privacidad y calidad

- No incluir nombres ni identificadores de candidatos, clientes o consultores. `supplier_id`, `product_id`, `programme_id` y `order_id` deben ser identificadores opacos/estables, no nombres ni texto libre.
- Costos no negativos; `historical_unit_cost` debe ser mayor que cero para calcular variación; `threshold_percent` no negativo. `variance_percent` puede ser negativo cuando el costo baja y la desviación absoluta supera el umbral.
- Mantener la moneda nativa (`EUR` para Valencia, `USD` para Miami); no convertir monedas en telemetría.
- Emitir una vez por línea de entrada confirmada que cumpla la regla. Conservar `event_id` al reintentar publicar.

### Brecha respecto al modelo actual y decisiones pendientes

El modelo actual `AssetEntry` contiene cantidad, proveedor textual, oficina, timestamp y usuario, pero no costo unitario/total ni un identificador estable de proveedor; el producto se representa por `asset_id`, y no se muestran `programme_id`, categorías del briefing ni moneda explícita. El modelo tampoco ofrece un baseline histórico de precios. Por tanto, el evento no se puede calcular fielmente con los datos revisados. Antes de instrumentarlo hay que mapear producto/programa/categoría, añadir/obtener costo y moneda, resolver `supplier_id` estable y decidir con negocio la población histórica, ventana o promedio, umbral final (10% es solo ejemplo del briefing) y tratamiento de descensos. Este plan fija el contrato objetivo y deja explícita esa aprobación pendiente; no inventa un histórico ni altera la métrica solicitada.

## Eventos adicionales seleccionados

Los siguientes eventos fueron seleccionados para ampliar la observabilidad de autenticación, rechazos de inventario e incidencias. Cada uno conserva el envelope estándar (`event_id`, `timestamp` ISO 8601, `session_id`, `user_id`, `event_type`, `schemaVersion`, `requestId`, `properties`); los identificadores de contexto pueden ser `null` cuando no estén disponibles. Los schemas son contratos objetivo y no describen instrumentación ya desplegada.

## `auth_login_attempted`

### Propósito

- **Disparador:** emitir un evento por cada intento procesado por `POST /auth/login`, tanto si la autenticación tiene éxito como si falla. Un intento solo se considera exitoso cuando el endpoint valida al usuario activo y genera el token.
- **Hipótesis:** medir la tasa de éxito/fallo y detectar aumentos anómalos de fallos de autenticación sin recopilar identificadores de acceso.
- **Decisión habilitada:** priorizar la investigación de incidentes de autenticación y mejorar la disponibilidad/experiencia del acceso.
- **Consumo:** procesar en streaming o en una ventana corta los conteos/tasas de fallos para detectar picos; usar batch para tendencias y reportes periódicos. El evento no debe disparar por sí solo el bloqueo de cuentas.
- **Granularidad:** un evento por solicitud de login procesada, sin agrupar; reintentos reales del usuario son intentos distintos.

### Contrato

El `event_type` es exactamente `auth_login_attempted`; el JSON Schema y un ejemplo ficticio están en [`auth_login_attempted.json`](./auth_login_attempted.json). `properties.result` indica `success` o `failure`. `properties.reason_code` es `authenticated` en caso de éxito, `authentication_failed` en fallo procesado por el endpoint y `null` cuando no aplique. El código de fallo es deliberadamente genérico: la respuesta actual no debe usarse para distinguir credenciales erróneas de una cuenta inactiva.

### Privacidad y calidad

- Nunca incluir email, username, contraseña, hash de contraseña, token, IP, user-agent ni el cuerpo de la petición.
- En éxito puede asociarse el `user_id` interno de la cuenta autenticada. En fallo, `user_id` debe ser `null`: no asociar el intento con el username/email enviado ni intentar identificar una cuenta.
- No incluir detalles de excepción ni mensajes de respuesta; usar solo los códigos controlados del schema. Proteger las métricas agregadas frente a cardinalidad/volumen abusivos.
- Usar un `event_id` único por intento y conservarlo en reintentos de publicación; `requestId` y `session_id` pueden ser `null` si el contexto no está disponible.

### Brecha respecto al código actual

`services/api/auth.py` implementa `POST /auth/login`: busca por username/email, verifica estado activo y contraseña, y devuelve el mismo HTTP 401 genérico para las condiciones fallidas. No registra evento alguno. El contrato no permite contabilizar solicitudes rechazadas antes de ejecutar el endpoint (por ejemplo, cuerpo/formulario inválido); para cubrirlas se necesitaría instrumentación de middleware con reglas explícitas. También hay que añadir o conectar un emisor fiable para el envelope y asegurar que el flujo de error emite el evento sin registrar credenciales.

## `outbound_order_rejected`

### Propósito

- **Disparador:** emitir un evento cuando una solicitud de salida de inventario es rechazada por una regla de negocio o de existencia del recurso, sin crear ni persistir una salida. Se pretende abarcar los motivos de rechazo de la operación, no errores de transporte o fallos internos no clasificados.
- **Hipótesis:** identificar motivos y recursos que concentran intentos de salida no realizables, para corregir disponibilidad, datos o reglas operativas.
- **Decisión habilitada:** priorizar reposición, revisión de datos de inventario o ajustes del proceso según el motivo agregado.
- **Consumo:** usar streaming únicamente para motivos que requieran intervención operativa inmediata; agregar el resto por día/semana en batch. No convertir cada rechazo en una alerta individual por defecto.
- **Granularidad:** un evento por solicitud rechazada. Reintentos de publicación conservan `event_id`; un nuevo intento HTTP es un evento distinto.

### Contrato

El `event_type` es exactamente `outbound_order_rejected`; el JSON Schema con ejemplo ficticio está en [`outbound_order_rejected.json`](./outbound_order_rejected.json). `properties.reason_code` usa códigos estables (por ejemplo `stock_insufficient`, `asset_not_found`, `invalid_exit_type`, `assignment_mismatch`, `policy_rejected` u `other`); no se envía el texto de error. `asset_id`, `requested_quantity` y `available_stock` son datos opcionales/nulos: solo se incluyen cuando existen y son fiables. `available_stock` se refiere al stock calculado al momento del rechazo, no a un valor persistido por el evento.

### Privacidad y calidad

- No incluir `assigned_to`, nombres de activos, destinatarios, texto libre, detalles de excepción ni identificadores de candidatos/clientes/consultores. `asset_id` solo puede usarse como identificador opaco y no personal.
- `requested_quantity` debe ser positivo y `available_stock` no negativo. No emitir disponibilidad si el motivo no es falta de stock o si no se pudo calcular con fiabilidad.
- Usar un código de rechazo de lista controlada; los errores de validación, autenticación, transporte o servidor no deben mapearse automáticamente a `other` sin una política de clasificación aprobada.
- `user_id` puede usar el identificador interno del actor autenticado; no incluir su nombre. Contexto de sesión y request puede ser nulo.

### Brecha respecto al código actual

`POST /inventory/orders/outbound` actualmente rechaza explícitamente una cantidad superior al stock (`stock_insufficient`) y un `asset_id` inexistente (404); las incoherencias de `exit_type`/`assigned_to` se validan antes de persistir (422). El contrato generaliza los códigos para los motivos seleccionados por el usuario, pero no implica que todos se emitan hoy. En particular, algunos errores de validación de Pydantic pueden producirse antes de entrar en la función de ruta y requieren decidir si se instrumentarán. La ruta actual incluye el nombre del activo en el texto de error: nunca copiar ese detalle a telemetría. Para contar con `office`, categoría, programa o moneda como dimensiones agregables se debe mapear el activo a metadatos canónicos; el contrato inicial evita exigir esos datos que no están garantizados en la solicitud o modelo revisados.

## `incident_created`

### Propósito

- **Disparador:** emitir solo después de que `POST /api/incidents` haya validado y persistido correctamente la incidencia y exista el registro resultante. No emitir por errores de validación ni por fallos de escritura.
- **Hipótesis:** analizar volumen y distribución de incidencias por categoría, origen, estado inicial y sede, sin inspeccionar su contenido narrativo.
- **Decisión habilitada:** orientar recursos de soporte y mejoras de proceso a las categorías, orígenes o sedes con mayor volumen.
- **Consumo:** registrar cerca de la confirmación de persistencia; usar batch para informes y tendencias. Reservar streaming para agregados/umbrales operativos aprobados, no para difundir cada descripción.
- **Granularidad:** un evento por incidencia creada. Una actualización posterior de estado no genera otro `incident_created`; requeriría un evento distinto.

### Contrato

El `event_type` es exactamente `incident_created`; el JSON Schema con ejemplo ficticio está en [`incident_created.json`](./incident_created.json). `properties` incluye el `incident_id` generado y las dimensiones categóricas `category`, `status`, `origin` y `branch`, con valores limitados a los enums del modelo actual. El timestamp del envelope registra el momento de captura; `incident_id` permite deduplicar/reconciliar sin copiar el registro completo.

### Privacidad y calidad

- Excluir siempre `title` y `description`, así como cualquier texto libre, datos de contacto, identificadores de candidatos/clientes/consultores y adjuntos.
- No inferir ni añadir un `created_by`: el modelo/persistencia revisados no exponen actualmente ese dato en el registro. `user_id` del envelope solo se incluirá si la identidad autenticada está disponible de forma explícita y su uso está aprobado; en otro caso será `null`.
- Validar los valores categóricos contra los enums del modelo. Mantener el mismo `event_id` en reintentos para evitar doble conteo; `incident_id` es la clave de la entidad, no sustituye al ID de evento.

### Brecha respecto al código actual

`services/api/incident_routes.py` valida el payload con `IncidentCreate` y llama a `IncidentStore.create`; el registro generado tiene UUID y timestamps. Los campos categóricos `category`, `status`, `origin` y `branch` son enums conocidos. La ruta está protegida por autenticación, pero no pasa el usuario a `IncidentStore.create`, y el modelo no almacena `created_by`; no se debe atribuir la creación sin definir ese vínculo. La emisión debe ocurrir después de la inserción exitosa y omitir expresamente `title`/`description`. `session_id` y `requestId` requieren un contexto de correlación que no aparece en el flujo revisado.

## Oportunidades adicionales de observabilidad

Estos eventos completan el catálogo propuesto con validación de inventario, expiración de sesiones, rendimiento, errores de frontend y navegación. Sus hipótesis y decisiones están acotadas para evitar captura «por si acaso».

## `inventory_validation_failed` (propuesto)

- **Capturamos `inventory_validation_failed` porque necesitamos saber** qué tipos de orden y etapas de validación fallan con mayor frecuencia, **lo que nos permite tomar la decisión** de corregir reglas confusas, UX o datos de catálogo.
- **Disparador/granularidad:** un evento por fallo controlado de validación o regla de negocio en solicitudes de entrada/salida, nunca por excepción interna sin clasificar. Excluir fallos de autenticación y transporte.
- **Allowlist `properties`:** `order_type`, `failure_stage`, `reason_code`, `asset_id` (opcional y opaco). No incluir el valor inválido, el cuerpo, mensajes de validación, ruta cruda ni stack trace.
- **Entrega:** captura en el momento del fallo para que un pico pueda detectarse operativamente; análisis de distribución por motivo en batch. Limitar tasa por usuario/ventana y agregar avisos para evitar que un error de cliente genere ruido excesivo.
- **PII:** potencialmente el request puede contener datos libres; descartar el payload y emitir exclusivamente enums/códigos permitidos. La instrumentación debe clasificar antes de emitir.
- **Brecha:** los errores de validación pueden surgir en FastAPI antes de la ruta; para cubrirlos habrá que añadir un handler/middleware que extraiga solo tipos de campo predefinidos sin registrar valores.

## `api_session_expired` (propuesto)

- **Capturamos `api_session_expired` porque necesitamos saber** cuántas solicitudes autenticadas fallan por token expirado o inválido y en qué áreas ocurre, **lo que nos permite tomar la decisión** de mejorar renovación de sesión y reducir interrupciones en el backoffice.
- **Disparador/granularidad:** un evento por solicitud a endpoint protegido cuyo middleware clasifique como token expirado, token inválido o credenciales ausentes; si el producto decide contar sesiones y no solicitudes, deduplicar por `session_id` dentro de una ventana definida.
- **Allowlist `properties`:** `route_group`, `auth_outcome`. Nunca token, cabecera Authorization, URL completa, query string ni identificadores enviados en credenciales.
- **Entrega:** el conteo agregado puede procesarse en batch; usar ventana corta/stream solo si un pico afecta acceso operativo. Throttle: máximo una emisión por `session_id` y grupo de ruta cada minuto, manteniendo un contador agregado de los suprimidos.
- **PII:** `user_id` y `session_id` pueden ser identificadores seudónimos; restringir acceso y retención, y usar `null` cuando no se pueda asociar de forma segura.
- **Brecha:** la API usa JWT y dependencias de autenticación, pero no se verificó un evento diferenciado de expiración; se requiere clasificador seguro y emisión desde el manejo común de autenticación.

## `api_latency_recorded` (propuesto)

- **Capturamos `api_latency_recorded` porque necesitamos saber** qué familias de endpoints tardan más y con qué clase de respuesta, **lo que nos permite tomar la decisión** de optimizar o escalar primero los flujos que degradan la operación.
- **Disparador/granularidad:** medición por solicitud completada, pero publicar agregados por ruta agrupada y ventana temporal en lugar de cada muestra individual en el pipeline analítico.
- **Allowlist `properties`:** `route_group`, `method`, `status_class`, `duration_ms`. No incluir URL cruda, query, body ni identificadores de recurso.
- **Entrega:** batch periódico para tendencias y alertas sobre percentiles; stream solo para detectar degradación crítica si un umbral de SLO acordado lo exige. Muestreo configurable (por ejemplo, 10% en tráfico normal y 100% para errores/latencias extremas) y límites de volumen.
- **PII:** no es necesaria para la hipótesis; `session_id`, `user_id` y `requestId` deben ser nulos en métricas agregadas salvo necesidad de diagnóstico aprobada.
- **Brecha:** middleware HTTP puede medir duración, método y clase HTTP; falta definir grupos de rutas, SLO y retención, y asegurar que rutas/IDs concretos no creen cardinalidad.

## `frontend_error_reported` (propuesto)

- **Capturamos `frontend_error_reported` porque necesitamos saber** qué clases de error interrumpen más las tareas y en qué áreas, **lo que nos permite tomar la decisión** de priorizar correcciones frontend por impacto operativo.
- **Disparador/granularidad:** cada error no controlado o fallo de red relevante, con deduplicación por clase/área durante una ventana corta para evitar tormentas de eventos.
- **Allowlist `properties`:** `error_class`, `area`, `severity`. No stack trace, mensaje crudo, URL, texto introducido ni datos de formularios.
- **Entrega:** stream para errores fatales que bloqueen una tarea; batch para conteos y tendencias. Throttle/debounce por sesión, clase y área (una muestra por minuto, con contador agregado de repeticiones).
- **PII:** mensajes y stack traces pueden contener datos sensibles; se excluyen totalmente del contrato, no se sanitizan para luego transmitirlos.
- **Brecha:** requiere instrumentación en el cliente y catálogo estable de errores; no se encontró un emisor global al revisar la estructura de la aplicación.

## `backoffice_section_viewed` (propuesto)

- **Capturamos `backoffice_section_viewed` porque necesitamos saber** qué secciones del backoffice se usan y cuáles quedan infrautilizadas, **lo que nos permite tomar la decisión** de simplificar navegación y enfocar mejoras de producto.
- **Disparador/granularidad:** primera vista de una sección tras entrar en ella; no emitir en cada render ni por recursos/API de la misma pantalla.
- **Allowlist `properties`:** `section` con enum de secciones. No registrar URL, parámetros, texto de búsqueda, contenido visto ni historial individual detallado.
- **Entrega:** batch es suficiente para decisiones de adopción; conservar timestamp para cohortes. Debounce: una vista por sección y sesión cada 30 segundos; mantener conteos si hay repeticiones suprimidas solo si una pregunta de negocio lo requiere.
- **PII:** la navegación puede revelar patrones de actividad de operadores; usar `user_id` seudónimo solo si es necesario y aprobado, y reportar de forma agregada.
- **Brecha:** el backoffice incluye varias vistas, pero debe añadirse un hook de navegación centralizado y definir retención/acceso para los datos de uso.

## Envelope, allowlists y cobertura de categorías

`docs/telemetry/event-schemas.json` es el registro validable de los 13 contratos (5 obligatorios y 8 propuestos), con cada schema independiente integrado en `oneOf`. Los campos de envelope se mantienen consistentes: `event_id` UUID, `timestamp` ISO 8601, `session_id` y `user_id` seudónimos o `null`, `event_type` en taxonomía entidad_acción, `schemaVersion`, `requestId` y `properties`. Cada schema restringe el objeto raíz y `properties` con `additionalProperties: false`; esto hace del conjunto de claves declaradas una allowlist ejecutable. Las allowlists de `properties` son:

| Tipo | Allowlist `properties` |
|---|---|
| `inbound_order_created` (obligatorio, inventario) | `office`, `product_id`, `product_category`, `programme_id`, `quantity`, `currency`, `order_id`, `supplier_id`, `unit_cost`, `total_cost` |
| `outbound_order_created` (obligatorio, inventario) | `office`, `product_id`, `product_category`, `programme_id`, `quantity`, `currency`, `order_id`, `delivery_type` |
| `stock_threshold_triggered` (obligatorio, inventario) | `office`, `product_id`, `product_category`, `programme_id`, `quantity`, `currency`, `stock_before`, `minimum_stock`, `triggering_order_id` |
| `direct_stock_edit_rejected` (obligatorio, inventario) | `office`, `product_id`, `product_category`, `programme_id`, `quantity`, `currency`, `stock_before`, `rejection_reason` |
| `kit_cost_variance_detected` (obligatorio, inventario) | `office`, `product_id`, `product_category`, `programme_id`, `quantity`, `currency`, `order_id`, `supplier_id`, `unit_cost`, `historical_unit_cost`, `variance_percent`, `threshold_percent` |
| `auth_login_attempted` (propuesto, autenticación) | `result`, `reason_code` |
| `outbound_order_rejected` (propuesto, inventario) | `reason_code`, `asset_id`, `requested_quantity`, `available_stock` |
| `incident_created` (propuesto, incidencias) | `incident_id`, `category`, `status`, `origin`, `branch` |
| `inventory_validation_failed` (propuesto, inventario/errores) | `order_type`, `failure_stage`, `reason_code`, `asset_id` (opcional) |
| `api_session_expired` (propuesto, autenticación) | `route_group`, `auth_outcome` |
| `api_latency_recorded` (propuesto, rendimiento) | `route_group`, `method`, `status_class`, `duration_ms` |
| `frontend_error_reported` (propuesto, errores) | `error_class`, `area`, `severity` |
| `backoffice_section_viewed` (propuesto, navegación) | `section` |

Los eventos de negocio no requieren PII en `properties`; se excluyen nombres, correos, credenciales, destinatarios y textos libres. Los identificadores de usuario/sesión/request pueden ser sensibles aun seudonimizados: se minimizan, se permiten nulos y deben tener acceso y retención restringidos. Los schemas JSON individuales definen para cada propiedad tipo, obligatoriedad, descripción, enums y límites.

El envelope es idéntico en los 13 schemas: `event_id` (string UUID, requerido), `timestamp` (string date-time ISO 8601, requerido), `session_id` (string seudónimo o `null`, requerido), `user_id` (string interno/seudónimo o `null`, requerido), `event_type` (string constante del evento, requerido), `schemaVersion` (string semver, requerido), `requestId` (string correlativo o `null`, requerido) y `properties` (objeto, requerido). No se permiten claves adicionales ni en el envelope ni en `properties`.

En la tabla, las claves de allowlist enumeradas son **requeridas**, salvo las que llevan `(opcional)`; pueden admitir `null` solo donde el schema así lo define. La descripción, tipo preciso, enums, rangos y condiciones cruzadas están en cada schema JSON referenciado. El campo opcional `asset_id` siempre es un identificador opaco no personal.

## Riesgos, exclusiones y decisiones pendientes

- **Acceso y minimización:** no capturar contraseñas, tokens, correo/username, nombres, `assigned_to`, título/descripción de incidencias, payloads, mensajes de error, stack traces, URLs/query completas, IP o user-agent. Se excluyen por riesgo de PII, secretos, cardinalidad o costo; no se intenta conservarlos mediante sanitización parcial.
- **Validación de inventario:** se incluye un evento propuesto porque responde a una oportunidad operativa concreta, pero capturar valores rechazados podría filtrar entrada libre. Solo códigos cerrados y datos opacos; si no se puede clasificar con seguridad, no emitir.
- **Edición directa del stock:** el briefing exige observar el rechazo. El código revisado no ofrece esa ruta; el evento queda como requisito objetivo y no debe simularse desde lecturas o ajustes de stock.
- **Sesiones expiradas y errores frontend:** no se deben emitir por defecto en cada solicitud/render; usar deduplicación, ventanas y contadores para controlar volumen. No habilitar bloqueo automático por métricas sin proceso de revisión.
- **Abandono de flujo:** se exploró como oportunidad de navegación, pero se descarta por ahora porque no hay definición fiable de inicio/fin de flujo ni señal explícita de abandono. `backoffice_section_viewed` responde a adopción sin inferir intención.
- **Captura de payloads/telemetría detallada de usuario:** descartada por sensibilidad, costo y necesidad no demostrada. No incluir el idioma de interfaz como proxy de oficina; son dimensiones independientes.
- **Batch/stream:** stream se justifica solo donde un pico o bloqueo requiere reacción rápida (umbral de stock, fallos de login, error fatal); analítica de costos, consumo, incidencias, adopción y tendencias se agrega en batch. Un contrato que define stream no implica infraestructura desplegada.

Antes de producción quedan pendientes la instrumentación de envelope/correlación, mapeo canónico de productos/programas/categorías, umbrales de alertas, retención y controles de acceso, política de muestreo y aprobación de identificadores seudónimos. El throttle debe conservar conteos de supresión cuando sean necesarios para que el muestreo no sesgue las decisiones.
