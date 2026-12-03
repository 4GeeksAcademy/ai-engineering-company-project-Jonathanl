# Auditoría de serialización de la API

**Estado:** verificación completada
**Alcance:** endpoints HTTP declarados en `services/api/app.py` y routers incluidos por `create_app()`. Se revisaron los esquemas backend, la interfaz backoffice estática y el consumidor `uis/talent-pipeline` cuando llama a esta API.  
**Fuera de alcance:** cambios a rutas, modelos, contratos o persistencia fuera de los ajustes de serialización descritos en este informe.

## Fase 1 — Auditoría inicial

### Criterios de clasificación

- ✅ **Ya serializado:** tiene `response_model` explícito y su proyección satisface al consumidor sin exponer campos innecesarios.
- ⚠️ **Parcialmente serializado:** tiene `response_model`, pero el payload es demasiado amplio, el esquema no representa la respuesta prevista o el tipo/contrato está incompleto.
- ❌ **Sin serializar:** no declara `response_model` explícito. Incluye respuestas dict, respuestas de texto/binarias, redirecciones y `204`; no significa necesariamente que FastAPI esté serializando un ORM crudo.
- La clasificación original se conserva como referencia histórica; el estado final refleja el contrato implementado y verificado. Las respuestas de error y códigos HTTP se anotan aparte cuando ayudan a comprender el contrato.

### Resultado original

| Estado original | Cantidad |
| --- | ---: |
| ✅ | 5 |
| ⚠️ | 16 |
| ❌ | 9 |

> `DELETE /users/{user_id}` se marca ❌ por no declarar `response_model`, aunque `204 No Content` es un contrato correcto sin cuerpo y no debe recibir un modelo JSON. Se conserva la clasificación estricta por presencia de modelo y se registra la excepción semántica en su fila. Las rutas de archivo/redirección tampoco deben forzarse a modelos JSON incompatibles.

Se conserva el estado observado antes de implementar la Fase 2. Las tablas de fases posteriores registran el contrato implementado junto con el estado original de cada ruta.

- **Original ✅ (5):** `POST /auth/login`, `GET /auth/me`, `GET /inventory/products`, `POST /inventory/products`, `GET /inventory/products/{asset_id}`.
- **Original ⚠️ (16):** `POST /users`, `GET /users`, `GET /users/{user_id}`, `PUT /users/{user_id}`, `GET /profiles/me`, `PUT /profiles/me`, `GET /api/suppliers`, `POST /api/suppliers`, `GET /api/suppliers/{supplier_id}`, `PATCH /api/suppliers/{supplier_id}`, `POST /api/incidents`, `GET /api/incidents`, `GET /api/incidents/{incident_id}`, `PATCH /api/incidents/{incident_id}/status`, `POST /inventory/orders/inbound`, `POST /inventory/orders/outbound`.
- **Original ❌ (9):** `POST /auth/forgot-password`, `POST /auth/reset-password`, `POST /auth/change-password`, `DELETE /users/{user_id}`, `GET /api/incidents/summary`, `POST /api/incidents/analyze`, `GET /api/incidents/results/export`, `GET /inventory/orders`, `GET /`.

## Fase 2 — Implementación y cambios por endpoint

Se añadieron o ajustaron modelos de respuesta y de entrada, y se limitaron las proyecciones a los campos requeridos por los consumidores. Las tablas siguientes conservan el estado original y describen el contrato resultante.

## Autenticación y usuarios

| Estado final | Estado original | Método y ruta | Propósito / consumidor | Respuesta actual | Uso observado, riesgo y verificación |
| --- | --- | --- | --- | --- |
| ✅ | ✅ | `POST /auth/login` | Iniciar sesión; backoffice y talent-pipeline. | `response_model=AccessToken`: `access_token`, `token_type`. | La verificación manual confirmó respuesta sin credenciales ni email. |
| ✅ | ✅ | `GET /auth/me` | Obtener cuenta autenticada; talent-pipeline. | `response_model=AuthenticatedUser`: `email`, `role`, `profile` (`AuthenticatedProfile`). | Email propio permitido; perfil proyectado a `name`, `phone`, `address`. Verificado manualmente; no expone hash, token o IDs internos. |
| ✅ | ❌ | `POST /auth/forgot-password` | Solicitar recuperación; talent-pipeline. | `response_model=MessageResponse`; mensaje genérico. | Verificado por OpenAPI/suite: mensaje indistinguible sin email/token. |
| ✅ | ❌ | `POST /auth/reset-password` | Canjear token y contraseña nueva; talent-pipeline. | `response_model=MessageResponse`. | Verificado por OpenAPI/suite: confirmación sin email, contraseña ni token. |
| ✅ | ❌ | `POST /auth/change-password` | Cambiar contraseña autenticada; talent-pipeline. | `response_model=MessageResponse`. | Verificado por OpenAPI/suite: confirmación sin datos de cuenta/credenciales. |
| ✅ | ⚠️ | `POST /users` | Registro público; talent-pipeline. | `response_model=UserRegistrationResponse`: `id`, `is_active`, `role`, `created_at`. Entrada `UserCreate` restringida. | Verificado manualmente: sin email, contraseña ni hash; rol público fijo a `user`. |
| ✅ | ⚠️ | `GET /users` | Listar usuarios; solo admin. | `response_model=list[UserPublic]`. | Contrato verificado por schema/OpenAPI y suite; sin hash/token. |
| ✅ | ⚠️ | `GET /users/{user_id}` | Consultar cuenta propia o por admin. | `response_model=UserPublic`. | Contrato verificado por schema/OpenAPI y suite; sin hash. |
| ✅ | ⚠️ | `PUT /users/{user_id}` | Actualizar email propio o rol por admin. | `response_model=UserPublic`; entrada `UserUpdate` restringida. | Entrada separada y salida sin hash/token; verificado por suite. |
| ✅ | ❌ | `DELETE /users/{user_id}` | Eliminar cuenta por admin. | `response_model=None`, status `204`; sin cuerpo. | Excepción intencional y verificada en OpenAPI: no se fuerza un modelo JSON a `204`. |
| ✅ | ⚠️ | `GET /profiles/me` | Ver perfil propio; talent-pipeline. | `response_model=ProfileData`: `name`, `phone`, `address`. | Verificado por schema/suite: elimina IDs internos. |
| ✅ | ⚠️ | `PUT /profiles/me` | Actualizar perfil propio; talent-pipeline. | `response_model=ProfileData`; entrada `ProfileUpdate` restringida. | Verificado por schema/suite: respuesta mínima e input separado. |

## Proveedores, incidencias e inventario

| Estado final | Estado original | Método y ruta | Propósito / consumidor | Respuesta actual | Uso observado, riesgo y verificación |
| --- | --- | --- | --- | --- |
| ✅ | ⚠️ | `GET /api/suppliers` | Listar y filtrar proveedores; backoffice. | `response_model=list[SupplierListItem]`: campos de tabla, sin notas. | Contrato verificado; email se conserva porque se muestra en tabla y notas quedan para detalle. |
| ✅ | ⚠️ | `POST /api/suppliers` | Crear proveedor; backoffice. | `response_model=SupplierCreateResponse`; entrada `SupplierCreate` con `extra="forbid"`. | OpenAPI/suite verificados: confirmación compacta sin notas/email. |
| ✅ | ⚠️ | `GET /api/suppliers/{supplier_id}` | Consultar proveedor; sin consumidor directo localizado en UI. | `response_model=SupplierDetail`. | OpenAPI/suite verificados: detalle conserva notas expresamente como dato de ficha. |
| ✅ | ⚠️ | `PATCH /api/suppliers/{supplier_id}` | Cambiar tarifa o estado; backoffice. | `response_model=SupplierUpdateResponse`; entrada `SupplierUpdate` limitada. | OpenAPI/suite verificados: proyección limitada a los campos usados por consumidor. |
| ✅ | ⚠️ | `POST /api/incidents` | Crear incidencia; gestor backoffice. | `response_model=IncidentCreateResponse`; entrada `IncidentCreate` documentada. | OpenAPI/suite verificados: confirmación compacta; errores personalizados permanecen. |
| ✅ | ⚠️ | `GET /api/incidents` | Listado filtrable del gestor backoffice. | `response_model=list[IncidentListItem]`. | OpenAPI/suite verificados: proyección de lista omite `updated_at` no presentado en tabla. |
| ✅ | ❌ | `GET /api/incidents/summary` | Métricas del gestor; shell backoffice. | `response_model=IncidentSummary`: agregado de mapas tipados. | OpenAPI/suite verificados: agregado compacto sin PII. |
| ✅ | ⚠️ | `GET /api/incidents/{incident_id}` | Detalle individual; no se encontró uso UI directo. | `response_model=Incident` con descripción y timestamps. | OpenAPI/suite verificados: detalle tipado, sin campos personales ni relaciones. |
| ✅ | ⚠️ | `PATCH /api/incidents/{incident_id}/status` | Cambio de estado; gestor backoffice. | `response_model=IncidentStatusResponse`; entrada `IncidentStatusPayload`. | OpenAPI/suite verificados: salida mínima y entrada separada. |
| ✅ | ❌ | `POST /api/incidents/analyze` | Analizar CSV agregado; página estática de analizador. | `response_model=IncidentAnalysisResponse` y esquema multipart explícito con archivo binario `file` requerido. | OpenAPI/suite verificados: entrada y salida documentadas; métricas tipadas, sin filas, emails ni descripciones. |
| ✅ | ❌ | `GET /api/incidents/results/export` | Descargar CSV agregado; página estática de analizador. | `response_model=None`; respuesta `text/csv` y error JSON 404 documentados. | Excepción justificada y verificada: archivo no JSON, sin modelo incompatible. |
| ✅ | ✅ | `GET /inventory/products` | Catálogo de activos y existencias; talent-pipeline. | `response_model=list[AssetResponse]`. | Contrato verificado: campos consumidos y stock calculado no escribible. |
| ✅ | ✅ | `POST /inventory/products` | Crear activo; talent-pipeline. | `response_model=AssetResponse`; entrada `AssetRequest`. | OpenAPI/suite verificados: entrada/salida separadas; omite columnas internas. |
| ✅ | ✅ | `GET /inventory/products/{asset_id}` | Consultar activo/stock para validación de salida; talent-pipeline. | `response_model=AssetResponse`. | Contrato verificado: contiene stock necesario para validación de salida. |
| ✅ | ⚠️ | `POST /inventory/orders/inbound` | Registrar entrada; talent-pipeline. | `response_model=AssetEntryResponse`; entrada `AssetEntryRequest`. | Contrato verificado: proyección de confirmación sin FK ni autor interno. |
| ✅ | ⚠️ | `POST /inventory/orders/outbound` | Registrar salida; talent-pipeline. | `response_model=AssetExitResponse`; entrada restringida y validada. | Contrato verificado: autor interno omitido; asignación validada en entrada. |
| ✅ | ❌ | `GET /inventory/orders` | Historial combinado de entradas y salidas; talent-pipeline. | `response_model=list[OrderResponse]`, unión discriminada; activo `{name, sku}`. | Contrato verificado: relación proyectada sin FK redundante; detalle propio del movimiento conservado. |

## Rutas de infraestructura y respuestas no JSON

| Estado final | Estado original | Método y ruta | Propósito / consumidor | Respuesta actual | Mejora / decisión propuesta |
| --- | --- | --- | --- | --- |
| ✅ | ❌ | `GET /` | Redirigir a backoffice. | `response_model=None`; `RedirectResponse` 302 a `/uis/backoffice/`; `Location` documentado. | Excepción justificada y verificada en OpenAPI: navegación no JSON; no se añade modelo incompatible. |

## Fase 3 — Verificación

- Suite backend: `DATABASE_URL=sqlite:////tmp/nexova-phase3-tests.db pytest -q services/api/tests` — **123 aprobadas, 0 fallos**. Se utilizó SQLite temporal para que las pruebas no requirieran una instancia externa de Supabase.
- Verificación manual con `TestClient` contra la aplicación y revisión de `/openapi.json`: `/docs` respondió 200; `POST /users` respondió 201 con `UserRegistrationResponse` (sin email ni contraseña/hash); `POST /auth/login` respondió 200 con `AccessToken` (sin email); y `GET /auth/me` respondió 200 con `AuthenticatedUser`, incluido email propio y perfil plano sin IDs internos.
- La ejecución encontró que `/auth/me` pasaba un `Profile` interno a `AuthenticatedProfile`, provocando un error Pydantic. Se corrigió construyendo explícitamente la proyección `name`, `phone`, `address`; la suite pasó después del cambio.
- Se verificó en OpenAPI el cuerpo multipart de `/api/incidents/analyze` (`file` binario requerido) y su modelo de salida. También se revisaron los contratos tipados restantes y las excepciones intencionales CSV, redirección y `204` sin cuerpo.

Todos los **30 endpoints** quedan ✅ como estado final. `DELETE /users/{user_id}` (204 sin cuerpo), `GET /api/incidents/results/export` (CSV) y `GET /` (redirect 302) son contratos de respuesta no JSON documentados y verificados; no se consideran faltantes que deban recibir un modelo JSON.

## Conteo de rutas

La aplicación declara **30 endpoints**: auth (5), usuarios (5), perfiles (2), proveedores (4), incidencias CRUD/métricas (5), análisis/export (2), inventario (6) y redirección raíz (1). Clasificación original: **5 ✅, 16 ⚠️ y 9 ❌**. Estado final tras Fase 3: **30 ✅**, incluidas las excepciones documentadas de CSV, redirección y `204` sin cuerpo.

## Observaciones transversales

### Resumen de cambios de Fase 2

- Se añadieron proyecciones de salida para registro, perfil, proveedores, incidencias y confirmaciones de movimientos; las entradas de escritura permanecen separadas y usan `extra="forbid"` donde corresponde.
- Se tiparon respuestas de resumen/análisis y el historial de inventario con una unión discriminada; la relación `asset` es una proyección `{name, sku}` y se omiten claves foráneas/UUID de autor redundantes.
- El endpoint `/api/incidents/analyze` declara en OpenAPI su cuerpo multipart con el campo `file` binario requerido, además del modelo de respuesta tipado.
- Todas las rutas JSON declaran `response_model`; CSV, redirect 302 y DELETE 204 declaran `response_model=None` y describen sus respuestas no JSON/sin cuerpo en OpenAPI.
- Pruebas de contrato añadidas/ajustadas para forma del listado de incidencias, sus esquemas OpenAPI y validación del request de salida de inventario.
- El estado final de las tablas se marca ✅ tras completar la verificación. La clasificación original de Fase 1 se conserva separadamente para el requisito de auditoría histórica.

1. **Credenciales y auth:** `User` sí contiene `hashed_password`, pero los endpoints de usuario expuestos usan esquemas públicos y no se observó fuga del hash. `POST /auth/login` retorna solo el token de acceso destinado al cliente. El registro, login y recuperación no reenvían email en el cuerpo; `/auth/me` puede devolver el email de la persona autenticada.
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
