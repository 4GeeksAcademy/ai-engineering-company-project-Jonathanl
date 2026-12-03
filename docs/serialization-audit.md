# Auditoría de serialización de la API

**Fase:** 2 — contratos implementados; pendiente verificación de Fase 3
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
| ❌ | `POST /auth/forgot-password` | Solicitar recuperación; talent-pipeline. | `response_model=MessageResponse`; mensaje genérico, sin email en la respuesta. | Implementado: respuesta indistinguible ante cuenta inexistente/inactiva y sin token/email. |
| ❌ | `POST /auth/reset-password` | Canjear token y contraseña nueva; talent-pipeline. | `response_model=MessageResponse`. | Implementado: confirma éxito sin devolver email, contraseña ni token. |
| ❌ | `POST /auth/change-password` | Cambiar contraseña autenticada; talent-pipeline. | `response_model=MessageResponse`. | Implementado: confirmación explícita sin datos de cuenta/credenciales. |
| ⚠️ | `POST /users` | Registro público; talent-pipeline. | `response_model=UserRegistrationResponse`: `id`, `is_active`, `role`, `created_at`. Entrada `UserCreate` restringida. | Implementado: proyección de registro sin email, contraseña ni hash. El rol se fija a `user`; el frontend solo evalúa éxito. |
| ⚠️ | `GET /users` | Listar usuarios; solo admin. | `response_model=list[UserPublic]`. | Contrato tipado explícito y sin hash/token; conserva email/UUID/actividad/rol/alta porque no se encontró un consumidor que permita una reducción segura de la cuenta administrativa. Verificar necesidad funcional en Fase 3. |
| ⚠️ | `GET /users/{user_id}` | Consultar cuenta propia o por admin. | `response_model=UserPublic`. | Contrato tipado explícito sin hash; conserva datos públicos de cuenta. No se encontró consumidor UI directo. |
| ⚠️ | `PUT /users/{user_id}` | Actualizar email propio o rol por admin. | `response_model=UserPublic`; entrada `UserUpdate` con `extra="forbid"`. | Contrato de entrada separado y restringido; salida no expone hash ni token. Mantiene campos públicos de cuenta para compatibilidad. |
| ❌ | `DELETE /users/{user_id}` | Eliminar cuenta por admin. | Sin `response_model`, status `204`; no retorna cuerpo. | Ningún payload JSON que optimizar. Preservar el contrato válido sin cuerpo; documentar el `204` como respuesta explícita en OpenAPI, sin añadir serializer JSON incompatible. |
| ⚠️ | `GET /profiles/me` | Ver perfil propio; talent-pipeline. | `response_model=ProfileData`: `name`, `phone`, `address`. | Implementado: elimina IDs internos; la respuesta solo corresponde al usuario autenticado. |
| ⚠️ | `PUT /profiles/me` | Actualizar perfil propio; talent-pipeline. | `response_model=ProfileData`; entrada `ProfileUpdate` restringida y separada. | Implementado: respuesta mínima consistente con lectura; la entrada rechaza campos extra. |

## Proveedores, incidencias e inventario

| Estado | Método y ruta | Propósito / consumidor | Respuesta actual | Uso observado, riesgo y mejora propuesta |
| --- | --- | --- | --- | --- |
| ⚠️ | `GET /api/suppliers` | Listar y filtrar proveedores; backoffice. | `response_model=list[SupplierListItem]`: UUID, nombre, país, categorías, tarifa, moneda, `updated_at`, estado, renovación y email de contacto; omite notas. | Implementado: conserva email porque la tabla lo muestra, pero restringe el listado para excluir `notes`; detalle separado contiene notas. |
| ⚠️ | `POST /api/suppliers` | Crear proveedor; backoffice. | `response_model=SupplierCreateResponse`: `id`, `name`; entrada `SupplierCreate` con `extra="forbid"`. | Implementado: respuesta compacta de confirmación, no repite notas ni email. |
| ⚠️ | `GET /api/suppliers/{supplier_id}` | Consultar proveedor; sin consumidor directo localizado en UI. | `response_model=SupplierDetail`; listado compartido más `notes`. | Implementado: endpoint de detalle conserva notas expresamente; email de contacto se mantiene como dato de ficha. |
| ⚠️ | `PATCH /api/suppliers/{supplier_id}` | Cambiar tarifa o estado; backoffice. | `response_model=SupplierUpdateResponse`; entrada `SupplierUpdate` restringida a tarifa/estado. | Implementado: solo expone identidad, tarifa/moneda, actualización y estado que el consumidor utiliza. |
| ⚠️ | `POST /api/incidents` | Crear incidencia; gestor backoffice. | `response_model=IncidentCreateResponse`: id, título, estado y `created_at`; entrada `IncidentCreate` documentada en OpenAPI y rechaza extras. | Implementado: respuesta compacta suficiente para confirmar creación; no repite descripción. Se mantiene la validación personalizada que entrega errores 400 aptos para el formulario. |
| ⚠️ | `GET /api/incidents` | Listado filtrable del gestor backoffice. | `response_model=list[IncidentListItem]`: id, título, descripción, categoría, estado, origen, sede y `created_at`. | Implementado: omite `updated_at`, que la tabla no presenta; mantiene descripción necesaria para el listado. |
| ❌ | `GET /api/incidents/summary` | Métricas del gestor; shell backoffice. | `response_model=IncidentSummary`: total y mapas tipados de estados, categorías, orígenes y sedes. | Implementado: agregado compacto tipado, sin PII. |
| ⚠️ | `GET /api/incidents/{incident_id}` | Detalle individual; no se encontró uso UI directo. | `response_model=Incident` con descripción y timestamps. | Esquema explícito de detalle separado del listado y de las confirmaciones; se conserva información para consumidores de detalle potenciales, sin campos personales ni relaciones. |
| ⚠️ | `PATCH /api/incidents/{incident_id}/status` | Cambio de estado; gestor backoffice. | `response_model=IncidentStatusResponse`: id, estado y `updated_at`; entrada `IncidentStatusPayload` documentada en OpenAPI. | Implementado: respuesta mínima para confirmación y actualización; transiciones permitidas se mantienen. |
| ❌ | `POST /api/incidents/analyze` | Analizar CSV agregado; página estática de analizador. | `response_model=IncidentAnalysisResponse` y submodelo `IncidentSatisfactionResponse`; entrada multipart documentada. | Implementado: métricas tipadas, media nullable; no devuelve filas, emails ni descripciones. |
| ❌ | `GET /api/incidents/results/export` | Descargar CSV agregado; página estática de analizador. | `response_model=None`; `Response` `text/csv` al éxito o error JSON 404; respuesta documentada en OpenAPI. | Excepción justificada: archivo no JSON, no se fuerza modelo incompatible. |
| ✅ | `GET /inventory/products` | Catálogo de activos y existencias; talent-pipeline. | `response_model=list[AssetResponse]`: id, nombre, SKU, categoría, oficina y stock calculado. | La tabla consume estos campos, incluido stock. Proyección compacta adecuada; `current_stock` se calcula, no debe aceptarse como entrada. |
| ✅ | `POST /inventory/products` | Crear activo; talent-pipeline. | `response_model=AssetResponse`; entrada `AssetRequest` con los campos escribibles. | La pantalla obtiene el activo creado/seleccionado para flujos operativos y el esquema omite columnas internas. Mantener entrada y salida separadas. |
| ✅ | `GET /inventory/products/{asset_id}` | Consultar activo/stock para validación de salida; talent-pipeline. | `response_model=AssetResponse`. | Consumidor usa `current_stock` (además de identidad del activo para presentación). Payload mínimo y adecuado. |
| ⚠️ | `POST /inventory/orders/inbound` | Registrar entrada; talent-pipeline. | `response_model=AssetEntryResponse`: id, cantidad y nombre del activo; entrada `AssetEntryRequest` restringida. | Implementado: proyección compacta de confirmación sin FK, `user_uuid` ni relación anidada; conserva los campos usados por la UI. |
| ⚠️ | `POST /inventory/orders/outbound` | Registrar salida; talent-pipeline. | `response_model=AssetExitResponse`: id, cantidad y nombre del activo; entrada `AssetExitRequest` restringida y validada por `model_validator`. | Implementado: confirmación compacta, autor interno omitido; categorías/oficinas y consistencia de asignación validadas en entrada. |
| ❌ | `GET /inventory/orders` | Historial combinado de entradas y salidas; talent-pipeline. | `response_model=list[OrderResponse]`, unión discriminada entry/exit; campos comunes y activo proyectado `{name, sku}`, sin FK `asset_id` ni `user_uuid`. | Implementado: proyección explícita de relación necesaria y detalle específico por tipo (supplier o exit_type/assigned_to). |

## Rutas de infraestructura y respuestas no JSON

| Estado | Método y ruta | Propósito / consumidor | Respuesta actual | Mejora / decisión propuesta |
| --- | --- | --- | --- | --- |
| ❌ | `GET /` | Redirigir a backoffice. | `response_model=None`; `RedirectResponse` 302 a `/uis/backoffice/`; `Location` documentado. | Excepción justificada: respuesta de navegación no JSON; no se añade modelo incompatible. |

## Conteo de rutas

La aplicación declara **30 endpoints**: auth (5), usuarios (5), perfiles (2), proveedores (4), incidencias CRUD/métricas (5), análisis/export (2), inventario (6) y redirección raíz (1). Clasificación resultante: **5 ✅, 16 ⚠️ y 9 ❌**.

## Observaciones transversales

### Cambios de Fase 2

- Se añadieron proyecciones de salida para registro, perfil, proveedores, incidencias y confirmaciones de movimientos; las entradas de escritura permanecen separadas y usan `extra="forbid"` donde corresponde.
- Se tiparon respuestas de resumen/análisis y el historial de inventario con una unión discriminada; la relación `asset` es una proyección `{name, sku}` y se omiten claves foráneas/UUID de autor redundantes.
- Todas las rutas JSON declaran `response_model`; CSV, redirect 302 y DELETE 204 declaran `response_model=None` y describen sus respuestas no JSON/sin cuerpo en OpenAPI.
- Pruebas de contrato añadidas/ajustadas para forma del listado de incidencias, sus esquemas OpenAPI y validación del request de salida de inventario.
- No se marca aún toda la tabla ✅: el estado de la columna conserva la clasificación histórica de Fase 1, conforme al requisito de actualizarla a ✅ únicamente después de completar Fase 3.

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
