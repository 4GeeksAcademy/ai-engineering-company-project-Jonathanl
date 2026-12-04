# Informe de optimización de caché y renderizado

## Alcance y evidencia

El middleware de medición de la API registra el método, la ruta (sin parámetros de consulta), el estado y la duración en milisegundos. Una prueba verifica que los valores de los parámetros de consulta no aparezcan en los registros. El benchmark del inventario utilizó un archivo SQLite nuevo y aislado, datos sintéticos y `TestClient` de FastAPI; no utilizó Supabase ni credenciales de producción.

| Endpoint | Filas antes (activos/entradas/salidas) | Filas después | Fallo en BD vacía, mediana/p95 | Fallo en BD poblada, mediana/p95 |
|---|---:|---:|---:|---:|
| `GET /inventory/products` | 0/0/0 | 200/1.000/1.000 | 4,13/6,02 ms | 114,08/155,77 ms |
| `GET /inventory/orders` | 0/0/0 | 200/1.000/1.000 | 5,33/15,22 ms | 570,56/756,19 ms |

El benchmark invalida explícitamente la caché en proceso antes de cada muestra de «fallo» y mide por separado las muestras «acierto» con la caché caliente. Con la base poblada, las medianas/p95 de los aciertos fueron 3,87/8,31 ms para productos y 37,35/58,90 ms para órdenes. Estas cifras muestran el ahorro local respecto a los fallos; no son mediciones de producción.

Las mediciones incluyen la sobrecarga de `TestClient` y del middleware, por lo que no representan la latencia de producción. Sí muestran cómo aumenta el coste con el volumen sintético. Este repositorio no cuenta con telemetría de tráfico por endpoint, así que la frecuencia se estima a partir de los flujos de la interfaz y no se presenta como tráfico observado.

## Decisiones en el frontend

- **Tabla del pipeline de candidaturas:** `CandidateTable` se carga con `next/dynamic` solo cuando hay resultados en la lista filtrada. Es una interfaz de lista considerable y repetida, innecesaria durante la carga inicial, los estados de carga/error o cuando no hay resultados. Diferirla evita incluir su código en el fragmento inicial de la página.
- **Notas internas de candidaturas:** `CandidateNotes` se carga dinámicamente y la solicitud de notas no se realiza hasta que el usuario pulsa «Cargar notas internas». Las notas y sus controles para crear/eliminar son un flujo secundario del detalle, no necesario para mostrar la identidad y el estado de una candidatura. Así se difieren tanto el fragmento del componente como la solicitud de datos.
- **Resumen de stock del inventario:** los recuentos de stock bajo y sin stock usan una única reducción `useMemo` sobre `assets`, con `[assets]` como dependencia. Esto sustituye dos filtros completos del array por renderizado por un único recorrido O(n) cuando cambia el inventario. Se estima que evita trabajo repetido al actualizar los filtros; como no había una medición base con React Profiler, no se afirma una mejora de renderizado medida.

## Decisiones de caché en el backend

Ambos endpoints cacheados requieren autenticación y actualmente devuelven datos de inventario compartidos, pero las claves también están delimitadas por la identidad del engine de SQLAlchemy y el UUID del usuario autenticado. Esto evita que una respuesta de un usuario o de otra base de datos de prueba/aplicación se entregue a otro. Los valores se copian en profundidad al escribirlos y leerlos. La caché es local al proceso, segura para concurrencia y expira explícitamente.

| Endpoint | Evidencia de coste | Frecuencia | TTL | Invalidación |
|---|---|---|---:|---|
| `GET /inventory/products` | Con 200 activos y 2.000 movimientos sintéticos: fallo de 114,08 ms de mediana y 155,77 ms p95; acierto de 3,87/8,31 ms. El endpoint calcula el stock de cada activo. | Probablemente se consulta al explorar el inventario y desde ambos formularios de movimientos; no se ha medido con telemetría de producción. | 30 segundos | Se vacían las cachés de productos y órdenes tras crear correctamente un activo o registrar una entrada o salida. |
| `GET /inventory/orders` | Con 2.000 movimientos sintéticos: fallo de 570,56 ms de mediana y 756,19 ms p95; acierto de 37,35/58,90 ms. La implementación consulta un activo por cada movimiento. | Probablemente se consulta al abrir el historial de movimientos; no se ha medido con telemetría de producción. | 15 segundos | Se vacían las cachés de productos y órdenes tras las escrituras de inventario completadas correctamente. |

Para ejecutar el benchmark:

```bash
uv run python scripts/benchmark_inventory_cache.py --db-path /tmp/a-new-inventory-benchmark.sqlite3
```

Cada ejecución requiere una ruta SQLite temporal nueva. La invalidación de las muestras de fallo se realiza fuera del intervalo cronometrado; para las muestras de acierto, la clave se calienta antes de medir.

La caché en proceso es adecuada para esta configuración de aplicación/pruebas con un solo proceso. Con varios workers de API, cada worker tendría su propia caché; las escrituras procesadas por uno no invalidarían inmediatamente las cachés de los demás. El TTL corto limita esa antigüedad, pero no proporciona invalidación entre workers. Antes de depender de varios workers con requisitos estrictos de frescura, haría falta una caché compartida o invalidación respaldada por la base de datos.

## Frescura frente a rendimiento

El stock de productos es un dato operativo que puede cambiar cada vez que se registra una entrada o salida; por eso su TTL es de solo 30 segundos y las escrituras correctas invalidan la caché inmediatamente dentro del proceso. El historial cambia con esas mismas escrituras y tiene un TTL más corto, de 15 segundos, porque su reconstrucción es relativamente costosa y se espera que los movimientos recientes aparezcan. El TTL limita la antigüedad de datos modificados por fuera de la aplicación; las escrituras normales invalidan la caché de inmediato. Se acepta un periodo breve de datos desactualizados si los cambios provienen de otros escritores, a cambio de mejorar el rendimiento de lectura. Sin embargo, antes de aceptar una salida, la API calcula el stock desde la base de datos: los datos cacheados nunca autorizan cambios de stock.

## Inventario de endpoints FastAPI y revisión de candidatos

Esta revisión, basada en la implementación, cubre las 30 rutas HTTP declaradas por la aplicación. Las categorías de coste de los endpoints que no son lecturas del inventario son estimaciones basadas en el flujo de código, no latencias medidas. La frecuencia refleja el uso esperado de la interfaz o del flujo de trabajo, no telemetría de producción. Se excluyen `/docs`, `/redoc` y `/openapi.json`, generados por FastAPI, porque son rutas de documentación y no endpoints de negocio.

| Endpoint | Coste aproximado | Frecuencia esperada | Cambio de datos / decisión de caché |
|---|---|---|---|
| `POST /auth/login` | Moderado (verificación del hash de contraseña) | Ocasional; solo al iniciar sesión | Las credenciales/el estado pueden cambiar; flujo de autenticación, no cacheado. |
| `GET /auth/me` | Bajo (consulta de usuario y perfil) | Se repite al iniciar la aplicación con sesión | Cambian usuario/perfil; personalizado, no cacheado. |
| `POST /auth/forgot-password` | Alto/variable (consulta y solicitud externa de correo) | Raro, iniciado por el usuario | Crea un token de restablecimiento de un solo uso; mutación/efecto externo, no cacheado. |
| `POST /auth/reset-password` | Bajo–moderado | Raro | Consume un token y cambia la contraseña; no cacheado. |
| `POST /auth/change-password` | Moderado (verificación/hash de contraseña) | Raro | Cambia credenciales; no cacheado. |
| `POST /api/incidents` | Bajo–moderado (validación y escritura en TinyDB) | Ocasional, por informe | Añade un registro; no cacheado. |
| `GET /api/incidents` | Moderado (carga de la colección y filtrado en memoria) | Frecuente al explorar/filtrar | Cambia al crear o actualizar el estado; registros autenticados, no se eligió cachearlo en esta fase. |
| `GET /api/incidents/summary` | Moderado (recorre y agrega todos los incidentes) | Se repite al abrir el panel | Cambia al crear o actualizar el estado; posible candidato futuro, pero no se han medido su latencia ni frecuencia específicas. |
| `GET /api/incidents/{incident_id}` | Bajo (búsqueda individual) | Ocasional | Cambia al actualizar el estado; detalle, no cacheado. |
| `PATCH /api/incidents/{incident_id}/status` | Bajo–moderado (lectura, validación y escritura) | Ocasional | Mutación, no cacheado. |
| `POST /api/incidents/analyze` | Alto/variable (analiza y valida un CSV de hasta 5 MB) | Análisis manual ocasional | Reemplaza el último resultado en memoria del proceso; datos derivados de una carga y mutación, no cacheado. |
| `GET /api/incidents/results/export` | Bajo (lee el último CSV en memoria) | Ocasional, después del análisis | Depende del último análisis; estado local al proceso y mutable, no cacheado. |
| `GET /api/suppliers` | Bajo (carga 15 filas actuales/iniciales y filtra) | Frecuente en la interfaz de directorio | Cambia mediante escrituras de proveedores; conjunto pequeño y sin mediciones de latencia, no cacheado. |
| `POST /api/suppliers` | Bajo (validación y escritura en TinyDB) | Raro | Añade un proveedor; mutación, no cacheado. |
| `GET /api/suppliers/{supplier_id}` | Bajo (búsqueda individual) | Ocasional | Cambia mediante actualización; detalle, no cacheado. |
| `PATCH /api/suppliers/{supplier_id}` | Bajo (lectura y actualización) | Raro | Modifica un proveedor; no cacheado. |
| `POST /users` | Moderado (hash de contraseña y escrituras de usuario/perfil) | Bajo; registro | Añade identidad/perfil; mutación sensible, no cacheado. |
| `GET /users` | Bajo–moderado (lista de usuarios) | Flujo administrativo poco frecuente | Cambia el listado de usuarios; sensible/restringido a administración, no cacheado. |
| `GET /users/{user_id}` | Bajo (búsqueda individual) | Ocasional | Cambian los datos de usuario; privado y con control de acceso, no cacheado. |
| `PUT /users/{user_id}` | Moderado (autorización y actualización) | Raro | Cambia la cuenta o posiblemente el rol; no cacheado. |
| `DELETE /users/{user_id}` | Moderado (autorización, eliminación y comprobación del último administrador) | Muy raro | Elimina una cuenta; no cacheado. |
| `GET /profiles/me` | Bajo (consulta individual de perfil) | Se repite en las pantallas de cuenta | Cambian campos controlados por el usuario; privado, no cacheado. |
| `PUT /profiles/me` | Bajo (actualización del perfil) | Ocasional | Modifica datos personales; no cacheado. |
| `GET /inventory/products` | Alto con el volumen de datos de prueba (agregación del stock por activo); 114,08 ms de mediana en fallo / 3,87 ms en acierto | Probablemente frecuente en inventario y formularios de movimientos; no hay telemetría | Cambia al escribir productos o movimientos; TTL de 30 s, clave delimitada por usuario/engine e invalidación tras las escrituras compatibles. |
| `POST /inventory/products` | Bajo–moderado (inserta un activo) | Raro | Añade un producto; invalida ambas cachés, no se cachea la respuesta. |
| `GET /inventory/products/{asset_id}` | Moderado (un activo y agregación de su stock) | Ocasional, por ejemplo, en el formulario de salida | El stock cambia con frecuencia; deliberadamente no cacheado para mantener actualizada la validación de la interfaz. |
| `POST /inventory/orders/inbound` | Bajo–moderado (valida el activo e inserta un movimiento) | Ocasional | Cambia el stock y el historial; invalida ambas cachés, no se cachea la respuesta. |
| `POST /inventory/orders/outbound` | Moderado (comprobación de stock e inserción del movimiento) | Ocasional | Cambia el stock y el historial; la comprobación de la base de datos sigue siendo autoritativa e invalida ambas cachés. |
| `GET /inventory/orders` | Alto con el volumen de datos de prueba (lectura de movimientos y consultas de activo por movimiento); 570,56 ms de mediana en fallo / 37,35 ms en acierto | Probable al abrir el historial; no hay telemetría | Cambia al registrar entradas/salidas; TTL de 15 s, clave delimitada por usuario/engine e invalidación tras las escrituras compatibles. |
| `GET /` | Insignificante (redirección) | URL de entrada habitual | Comportamiento estático; no se añadió caché de respuesta. |

La instrumentación registra la latencia de cada solicitud, pero no agrega el número de llamadas, la cardinalidad de los parámetros de consulta ni la frecuencia por endpoint. Para obtener conclusiones de frecuencia representativas de producción se necesita telemetría específica.

## Qué no se cacheó y por qué

- **`GET /inventory/products/{asset_id}` no se cachea.** El formulario de salida lo usa para validar el stock actual del activo seleccionado. Devolver stock desactualizado podría confundir al usuario; las escrituras invalidan las cachés de listados y la comprobación autoritativa de la salida sigue consultando la base de datos. Se podría reconsiderar si las mediciones de latencia lo justifican.
- **Autenticación, perfiles, candidaturas/notas, análisis de incidentes y endpoints de mutación no se cachean.** Son personalizados, sensibles, dependientes de mutaciones o cálculos puntuales, y no hay evidencia actual de que una caché compartida sea segura o útil. En particular, no se usa una clave compartida para datos privados o de sesión.

## Validación y limitaciones

Las pruebas cubren la expiración TTL, las copias defensivas, las claves de caché de productos delimitadas por usuario y la invalidación tras registrar una entrada. La suite backend pasa (126 pruebas) y la compilación de Python se completa correctamente. También pasan el chequeo de tipos del frontend, Jest (2 suites, 6 pruebas) y la compilación de producción de Next.js, después de instalar las dependencias fijadas con `npm ci`. La instalación reportó 21 hallazgos de auditoría de dependencias (19 moderados, 1 alto y 1 crítico); no se aplicaron correcciones automáticas porque podrían alterar las versiones de las dependencias. El benchmark sintético no compara tráfico de producción con y sin caché. La frecuencia de solicitudes sigue sin medirse; por ello, la decisión se justifica principalmente por el coste local medido, los flujos probables de la interfaz, los TTL breves y la invalidación explícita. Se recomienda recopilar telemetría de producción para revisar los TTL y el impacto.
