# Auditoría de serialización de la API

**Fase:** 1 — auditoría del estado previo a implementación  
**Alcance:** endpoints HTTP declarados en `services/api/app.py` y routers incluidos por `create_app()`. Se revisaron los esquemas backend, la interfaz backoffice estática y el consumidor `uis/talent-pipeline` cuando llama a esta API.  
**Fuera de alcance:** cambios a rutas, modelos, contratos o persistencia; verificación manual en `/docs` propia de la Fase 3.

## Criterios

- ✅ **Ya serializado:** tiene `response_model` explícito y su proyección satisface al consumidor sin exponer campos innecesarios.
- ⚠️ **Parcialmente serializado:** tiene `response_model`, pero el payload es demasiado amplio, el esquema no representa la respuesta prevista o el tipo/contrato está incompleto.
- ❌ **Sin serializar:** no declara `response_model` explícito. Incluye respuestas dict, respuestas de texto/binarias, redirecciones y `204`; no significa necesariamente que FastAPI esté serializando un ORM crudo.
- Los estados describen el código observado antes de cualquier implementación. Las respuestas de error y los códigos HTTP se anotan aparte cuando ayudan a comprender el contrato.

## Resumen

| Estado original | Cantidad | Observación |
| --- | ---: | --- |
| ✅ | 5 | Contratos adecuados para el uso conocido. |
| ⚠️ | 16 | Existe `response_model`, pero se identificó email no necesario en registro, IDs de perfil no usados, respuestas completas en confirmaciones y/o movimientos con relaciones/datos amplios. |
| ❌ | 9 | Falta `response_model` explícito; incluye respuestas simples, agregación, archivo, redirección y `204` sin cuerpo. |

> `DELETE /users/{user_id}` se marca ❌ por no declarar `response_model`, aunque `204 No Content` es un contrato correcto sin cuerpo y no debe recibir un modelo JSON. Se conserva la clasificación estricta por presencia de modelo y se registra la excepción semántica en su fila. Las rutas de archivo/redirección tampoco deben forzarse a modelos JSON incompatibles.

## Autenticación y usuarios

| Estado | Método y ruta | Propósito / consumidor | Respuesta actual | Uso observado, riesgo y mejora propuesta |
| --- | --- | --- | --- | --- |
| ✅ | `POST /auth/login` | Iniciar sesión; backoffice y talent-pipeline. | `response_model=AccessToken`: `access_token`, `token_type`. | El consumidor usa el token. No incluye credenciales ni email; el access token es requerido, aunque sensible. El modelo explicita la respuesta mínima esperada para autenticación. |
| ✅ | `GET /auth/me` | Obtener cuenta autenticada; talent-pipeline. | `response_model=AuthenticatedUser`: `email`, `role`, `profile` (`Profile`). | La UI muestra el email y usa `profile.name`, `phone`, `address`. El email propio está permitido; no se observa consumo de `profile.id`/`user_id`. Evaluar una proyección de perfil de cuenta sin identificadores redundantes. No expone hash/token. |
| ❌ | `POST /auth/forgot-password` | Solicitar recuperación; talent-pipeline. | Sin `response_model`; dict `{message}` genérico, sin email en la respuesta. | La UI ignora el body y solo evalúa éxito/error. La forma genérica es adecuada frente a enumeración; añadir un esquema de mensaje explícito. |
| ❌ | `POST /auth/reset-password` | Canjear token y contraseña nueva; talent-pipeline. | Sin `response_model`; dict `{message}`. | La UI trata el éxito como `void`. No devuelve el email ni el token. Declarar una respuesta de confirmación explícita; nunca reflejar el token. |
| ❌ | `POST /auth/change-password` | Cambiar contraseña autenticada; talent-pipeline. | Sin `response_model`; dict `{message}`. | La UI trata el éxito como `void`. Escribir un modelo de confirmación explícito, sin devolver datos de cuenta/credenciales. |
| ⚠️ | `POST /users` | Registro público; talent-pipeline. | `response_model=UserPublic`: `id`, `email`, `is_active`, `role`, `created_at`. | El registro frontend solo necesita éxito antes de hacer login; la guía de esta auditoría indica no devolver email en registro público. Sustituir en una fase posterior por proyección mínima de confirmación (sin email, hash ni token). La petición ya usa `UserCreate` restringido, y el rol se fija a `user`. |
| ⚠️ | `GET /users` | Listar usuarios; solo admin. | `response_model=list[UserPublic]`. | Devuelve email, UUID, actividad, rol y alta. No se encontró UI consumidora de esta lista; documentar consumidor administrativo real antes de reducir más. Mantener fuera `hashed_password` (no incluido) y valorar campos mínimos según uso confirmado. |
| ⚠️ | `GET /users/{user_id}` | Consultar cuenta propia o por admin. | `response_model=UserPublic`. | Mismo modelo público amplio. No se encontró consumidor de esta ruta en las UIs revisadas; reducir a campos que una vista de cuenta realmente use. No expone hash. |
| ⚠️ | `PUT /users/{user_id}` | Actualizar email propio o rol por admin. | `response_model=UserPublic`; entrada `UserUpdate` con `extra="forbid"`. | No se encontró consumidor de la ruta; retorna email/rol/UUID/actividad/alta. Mantener entrada separada y restringida; confirmar las necesidades administrativas y minimizar la respuesta. |
| ❌ | `DELETE /users/{user_id}` | Eliminar cuenta por admin. | Sin `response_model`, status `204`; no retorna cuerpo. | Ningún payload JSON que optimizar. Preservar el contrato válido sin cuerpo; documentar el `204` como respuesta explícita en OpenAPI, sin añadir serializer JSON incompatible. |
| ⚠️ | `GET /profiles/me` | Ver perfil propio; talent-pipeline. | `response_model=Profile`: `id`, `user_id`, `name`, `phone`, `address`. | La UI consume `name`, `phone` y `address`. Los IDs no son usados por esa pantalla; considerar proyección solo de datos del perfil. Datos personales: devolver únicamente al propietario autenticado. |
| ⚠️ | `PUT /profiles/me` | Actualizar perfil propio; talent-pipeline. | `response_model=Profile`; entrada `ProfileUpdate` con `extra="forbid"`. | La UI consume los tres campos editables, sin IDs; respuesta incluye `id` y `user_id` innecesarios para ese consumidor. Mantener entrada separada y responder con la misma proyección mínima que la lectura. |

## Proveedores, incidencias e inventario

| Estado | Método y ruta | Propósito / consumidor | Respuesta actual | Uso observado, riesgo y mejora propuesta |
| --- | --- | --- | --- | --- |
| ⚠️ | `GET /api/suppliers` | Listar y filtrar proveedores; backoffice. | `response_model=list[Supplier]`: UUID, nombre, país, categorías, tarifa, moneda, `updated_at`, estado, renovación, email de contacto y notas. | La tabla usa todos esos campos (incluidos email/notas según vista); la home solo cuenta resultados. Es un listado potencialmente amplio con datos de contacto/notas y sin paginación. Confirmar necesidades de pantalla; si email/notas solo pertenecen a vista detalle, crear proyección de listado reducida y evitar traer campos personales/comerciales innecesarios. |
| ⚠️ | `POST /api/suppliers` | Crear proveedor; backoffice. | `response_model=Supplier`, devuelve todos los campos, incluidos `contact_email` y `notes`. Entrada `SupplierCreate` con `extra="forbid"`. | Tras crear, la UI solo usa `name` para confirmación y vuelve a cargar el listado. Responder una confirmación mínima o el subconjunto necesario, sin repetir notas/contacto. Mantener entrada distinta de salida. |
| ⚠️ | `GET /api/suppliers/{supplier_id}` | Consultar proveedor; sin consumidor directo localizado en UI. | `response_model=Supplier`, todos los campos de proveedor. | El detalle puede requerir la entidad completa, pero debe confirmarse su consumidor. Mantener campos opcionales solo si la pantalla los usa; no hay relación anidada. |
| ⚠️ | `PATCH /api/suppliers/{supplier_id}` | Cambiar tarifa o estado; backoffice. | `response_model=Supplier`, todos los campos. Entrada `SupplierUpdate` restringida a tarifa/estado y rechaza extras. | La UI usa `id`, `name`, `updated_at` tras tarifa y `id`, `name`, `status` tras cambio de estado. Reducir retorno a los campos de confirmación y actualización visual, sin repetir `notes`/email/categorías. |
| ⚠️ | `POST /api/incidents` | Crear incidencia; gestor backoffice. | `response_model=Incident` (campos de `IncidentCreate` más UUID y timestamps). | El formulario ignora el cuerpo y actualiza lista/resumen. Evitar repetir `description`/datos de incidencia que no necesita el confirmador; devolver confirmación mínima o conservar entidad solo si otros consumidores requieren esos campos. Entrada ya separada `IncidentCreate`, extras prohibidos. |
| ⚠️ | `GET /api/incidents` | Listado filtrable del gestor backoffice. | `response_model=list[Incident]`: id, título, descripción, categoría, estado, origen, sede y ambos timestamps. | UI usa todos excepto `updated_at` en filas; la descripción se muestra. Considerar proyección de listado que omita timestamp no usado, evaluar necesidad de descripción completa y añadir paginación si crece el histórico. La selección actual limita los campos al modelo, no a una proyección de listado específica. |
| ❌ | `GET /api/incidents/summary` | Métricas del gestor; shell backoffice. | Dict: `total`, `by_status`, `by_category`, `by_origin`, `by_branch`; sin `response_model`. | UI consume exactamente esas claves agregadas. Payload compacto y sin PII, pero conviene esquema tipado explícito con mapas/conteos para estabilizar contrato. |
| ⚠️ | `GET /api/incidents/{incident_id}` | Detalle individual; no se encontró uso UI directo. | `response_model=Incident`. | Devuelve también descripción y timestamps; el detalle podría justificarlo, pero falta consumidor identificado. Confirmar necesidad y mantener proyección de detalle separada si difiere de listado. |
| ⚠️ | `PATCH /api/incidents/{incident_id}/status` | Cambio de estado; gestor backoffice. | `response_model=Incident`. Entrada ad hoc `IncidentStatusPayload` restringida a `status`. | UI valida entidad completa y usa el status actualizado para confirmar; a continuación recarga el listado. Respuesta puede ser una confirmación con id/estado/updated_at en vez de la descripción completa. Mantener entrada dedicada y transiciones permitidas. |
| ❌ | `POST /api/incidents/analyze` | Analizar CSV agregado; página estática de analizador. | Sin `response_model`; dict agregado con total/válidos/inválidos, razones, categorías, estados y satisfacción. No devuelve filas, email ni descripciones. | La UI usa todos los campos de resumen. Definir modelo Pydantic explícito de métricas, con contadores/maps y `average` nullable; conservar privacidad y no serializar tickets originales. |
| ❌ | `GET /api/incidents/results/export` | Descargar CSV agregado; página estática de analizador. | Sin `response_model`; `Response` `text/csv` con descarga `results.csv`, o dict de error JSON 404. | No es JSON de dominio cuando tiene éxito. Documentar contrato de archivo y tipar/documentar explícitamente respuesta de error; no forzar un `response_model` JSON sobre CSV. |
| ✅ | `GET /inventory/products` | Catálogo de activos y existencias; talent-pipeline. | `response_model=list[AssetResponse]`: id, nombre, SKU, categoría, oficina y stock calculado. | La tabla consume estos campos, incluido stock. Proyección compacta adecuada; `current_stock` se calcula, no debe aceptarse como entrada. |
| ✅ | `POST /inventory/products` | Crear activo; talent-pipeline. | `response_model=AssetResponse`; entrada `AssetRequest` con los campos escribibles. | La pantalla obtiene el activo creado/seleccionado para flujos operativos y el esquema omite columnas internas. Mantener entrada y salida separadas. |
| ✅ | `GET /inventory/products/{asset_id}` | Consultar activo/stock para validación de salida; talent-pipeline. | `response_model=AssetResponse`. | Consumidor usa `current_stock` (además de identidad del activo para presentación). Payload mínimo y adecuado. |
| ⚠️ | `POST /inventory/orders/inbound` | Registrar entrada; talent-pipeline. | `response_model=AssetEntryResponse`: id, FK `asset_id`, quantity, supplier, oficina, fecha, `user_uuid` y objeto anidado `asset` con stock/detalles. | Tras guardar, UI solo muestra `quantity` y `asset.name`. La anidación duplica la identidad (`asset_id` + `asset.id`), calcula stock extra y envía UUID interno de usuario no mostrado. Responder solo id/quantity/nombre del activo o una confirmación mínima. Entrada `AssetEntryRequest` separada. |
| ⚠️ | `POST /inventory/orders/outbound` | Registrar salida; talent-pipeline. | `response_model=AssetExitResponse`: id, FK, cantidad, tipo, asignado, oficina, fecha, `user_uuid` y activo anidado. | Tras guardar, UI solo muestra cantidad y nombre de activo. Igual que inbound: proyección de confirmación reducida, sin `user_uuid` ni relación completa. Entrada `AssetExitRequest` separada; confirmar reglas de tipo/assigned_to en esquema (el método `validate_assigned_to` actual no está registrado como validador Pydantic). |
| ❌ | `GET /inventory/orders` | Historial combinado de entradas y salidas; talent-pipeline. | Dicts sin modelo de respuesta explícito; unión manual de movimientos con `id`, tipo, `asset_id`, cantidad, oficina, fecha, `user_uuid`, activo anidado, y supplier o exit_type/assigned_to. `OrderResponse` está definido pero no se usa en decorador. | El historial usa tipo, nombre y SKU de activo, cantidad, detalle supplier/asignado/tipo, oficina, fecha y actualmente presenta `user_uuid`. Fijar esquema discriminado entry/exit con campos comunes y proyección de activo (`name`, `sku`), decidir explícitamente si UUID del autor debe mostrarse o sustituirse por nombre/omitirse, y evitar FK redundante si objeto proyectado basta. No reutilizar los modelos de creación como respuestas. |

## Rutas de infraestructura y respuestas no JSON

| Estado | Método y ruta | Propósito / consumidor | Respuesta actual | Mejora / decisión propuesta |
| --- | --- | --- | --- | --- |
| ❌ | `GET /` | Redirigir a backoffice. | Sin modelo; `RedirectResponse` 302 a `/uis/backoffice/`. | Respuesta de navegación, no JSON. Registrar explícitamente que contrato es 302 + `Location`; no añadir un modelo JSON incompatible. |

## Conteo de rutas

La aplicación declara **30 endpoints**: auth (5), usuarios (5), perfiles (2), proveedores (4), incidencias CRUD/métricas (5), análisis/export (2), inventario (6) y redirección raíz (1). Clasificación resultante: **5 ✅, 16 ⚠️ y 9 ❌**.

## Observaciones transversales

1. **Credenciales y auth:** `User` sí contiene `hashed_password`, pero los endpoints de usuario expuestos usan `UserPublic`; no se observó fuga del hash. `POST /auth/login` retorna el token de acceso destinado al cliente. Ninguno de los flujos públicos de registro, login o recuperación debería reenviar email según el criterio de la tarea; `POST /users` es el caso observado que devuelve email en el cuerpo. `/auth/me` puede devolver el email de la persona autenticada.
2. **Respuestas sin modelo no son todas ORM crudo:** las respuestas faltantes son dicts de agregados, mensajes de confirmación, CSV, redirección, `204` o proyecciones manuales. No se identificó en este inventario un endpoint que retorne directamente un modelo ORM sin proyección; el riesgo comprobable es contrato no tipado, campos innecesarios o relaciones demasiado amplias.
3. **Entradas y salidas:** la API ya separa entradas en users, profiles, suppliers, incidents e inventory. `UserCreate`, `UserUpdate`, `ProfileUpdate`, `SupplierCreate`, `SupplierUpdate`, `IncidentCreate`, `IncidentStatusPayload` y los `*Request` de inventario limitan escrituras en distintos grados. Revisar validaciones de inventario y mantener `extra="forbid"` consistente como trabajo de fase posterior.
4. **Consumidores:** la UI backoffice consume incidencias/proveedores/auth; talent-pipeline consume auth, perfiles e inventario. No se localizó una UI que use `GET /users`, `GET /users/{id}`, `PUT /users/{id}` o `GET /api/suppliers/{id}`; confirmar consumidores externos antes de alterar esos contratos.
5. **Relaciones:** en inventario, el historial y las respuestas de alta de movimiento contienen FK y activo anidado. Para el historial, la UI usa `asset.name` y `asset.sku`; puede usar una proyección plana del activo o campos `asset_name`/`asset_sku`, omitiendo `current_stock`/categoría/oficina/SKU redundantes de otros contextos si no se usan. Conservar expresamente el detalle supplier o asignación del movimiento.
6. **Errores:** los handlers generan respuestas JSON específicas de error (`error`, `detail` o `error.field/message`) que no se modelan como respuestas exitosas; documentar contratos de error en OpenAPI/Fase 2 sin cambiar el comportamiento en esta fase.

## Fuentes revisadas

- `services/api/app.py` y routers `auth.py`, `users.py`, `profiles.py`, `suppliers.py`, `incident_routes.py`, `routers/inventory.py`.
- Modelos `user_models.py`, `supplier_models.py`, `incident_models.py`, `schemas_inventory.py`.
- Consumidores `uis/backoffice/incident-manager.js`, `uis/backoffice/incidents.js`, `uis/backoffice/suppliers.js`, `uis/backoffice/src/components/BackofficeShell.tsx`, `uis/talent-pipeline/src/lib/auth.ts`, `uis/talent-pipeline/src/lib/inventory.ts` y tipos/páginas de inventario.
- `j-contexto.md`, `j-instrucciones.md`, `services/api/README.md`.
