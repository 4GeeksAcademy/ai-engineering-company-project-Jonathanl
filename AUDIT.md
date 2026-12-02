# Auditoría de frontend — Nexova

## Alcance y evidencia

Este documento registra el análisis de código solicitado en `j-instrucciones.md` y las mediciones Lighthouse iniciales ya disponibles en `audit/before/`. Para el análisis se revisaron las páginas públicas estáticas (`uis/index.html` y `uis/application.html`), el backoffice de incidencias/proveedores (`uis/backoffice`) y el pipeline React (`uis/talent-pipeline`). Las propuestas de refactor son candidatas; todavía no se ha extraído ni integrado ninguna abstracción.

> **Nota sobre las mediciones:** los seis informes observados incluyen recursos de `chrome-extension://nmmicjeknamkfloonkhhcjmomieiodli` y estilos `.glasp-extension`, por lo que algunas auditorías de scripts/estilos pueden estar contaminadas por una extensión del navegador. Además, en los informes etiquetados como escritorio, `screenEmulation` declara dimensiones 412×823 y `mobile: true`; deben repetirse en un entorno limpio y con emulación desktop correcta antes de atribuir causas o declarar mejoras.

> **Medición y despliegue:** las puntuaciones listadas abajo son la línea base histórica recibida, no una comparación antes/después limpia. Las hojas `*.min.css` generadas están ignoradas por Git; el proceso de publicación/servido debe ejecutar el build CSS correspondiente para que las páginas estáticas no dependan del CDN.

## Lighthouse inicial

Las cifras de categorías se expresan en escala 0–1; las métricas se expresan en milisegundos salvo CLS. SEO queda en 0.60 en todos los informes; los JSON también informan `x-robots-tag: noindex, nofollow`, lo cual es una explicación probable que debe confirmarse en la configuración de despliegue.

| Vista | Modo (archivo) | Performance | Accessibility | Best Practices | SEO | FCP | LCP | TBT | CLS | Speed Index |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Home | Escritorio (`home-desktop.json`) | 0.79 | 1.00 | 1.00 | 0.60 | 502 | 526 | 287 | 0 | 4305 |
| Home | Móvil (`home-mobile.json`) | 0.75 | 1.00 | 1.00 | 0.60 | 1230 | 1230 | 1338 | 0 | 2123 |
| Application | Escritorio (`application-desktop.json`) | 1.00 | 1.00 | 1.00 | 0.60 | 496 | 501 | 4 | 0 | 545 |
| Application | Móvil (`application-mobile.json`) | 0.87 | 1.00 | 1.00 | 0.60 | 1694 | 1723 | 487 | 0 | 1694 |
| Dashboard | Escritorio (`dashboard-desktop.json`) | 1.00 | 1.00 | 1.00 | 0.60 | 260 | 292 | 1 | 0.00007562406869166098 | 511 |
| Dashboard | Móvil (`dashboard-mobil.json`) | 0.93 | 1.00 | 1.00 | 0.60 | 961 | 1122 | 332 | 0 | 961 |

### Lectura inicial

- La home tiene las puntuaciones de Performance más bajas (0.79 desktop y 0.75 móvil). El TBT móvil de 1338 ms es la señal de bloqueo más marcada en los datos disponibles; por sí sola no determina la causa. Hay que inspeccionar el desglose de oportunidades/diagnósticos y repetir la medición sin extensiones antes de decidir una corrección.
- Application baja a 0.87 en móvil y registra TBT 487 ms; la causa tampoco se puede concluir solo a partir de la puntuación resumida.
- El dashboard registra 0.93 en móvil y TBT 332 ms; desktop es 1.00 con CLS muy bajo (aprox. 0.000076).
- Accessibility y Best Practices son 1.00 en todos los informes. El SEO 0.60 es común y coincide con la señal `noindex, nofollow`; comprobar si es intencional en el entorno auditado.
- Estos valores son línea base reportada, no prueba de que una refactorización vaya a mejorar rendimiento. Los cambios propuestos abajo priorizan mantenibilidad y consistencia.

## Dashboard del backoffice — medición posterior

El usuario ejecutó Lighthouse en modo incógnito después del cambio. Las puntuaciones categóricas y métricas de tiempo reportadas fueron:

| Modo | Performance | Accessibility | Best Practices | SEO | FCP | LCP | TBT | CLS | Speed Index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Escritorio | 1.00 | 1.00 | 1.00 | 0.60 | 200 ms | 300 ms | 0 ms | 0 | 300 ms |
| Móvil | 0.99 | 1.00 | 1.00 | 0.60 | 900 ms | 1100 ms | 110 ms | 0 | 900 ms |

**Contexto de medición:** el usuario confirmó que las puntuaciones de Lighthouse son exactamente las mismas al medir las tres páginas con `build + start`; no hay cambios que hacer en las métricas. Se mantienen intactos todos los valores ya documentados. Esta confirmación no elimina las limitaciones de comparabilidad de la línea base archivada: los datos anteriores (`audit/before/dashboard-desktop.json` y `dashboard-mobil.json`) tenían recursos de una extensión Chrome y ambos declaraban emulación 412×823 con `mobile: true`; la línea base de escritorio no es comparable de forma fiable.

**Cambio implementado en el dashboard:** el render estático (shell, navegación y sección de módulos) quedó en un Server Component (`BackofficeShell`), mientras que la interacción del dashboard se aisló en `BackofficeDashboardClient`. Dentro de este componente, las tres tarjetas de métricas comparten el componente reutilizable `MetricCard`. Se conservaron el contenido, las clases y la lógica de autenticación/consulta.

**Validación técnica:** `npm run build` y `npm run typecheck` finalizaron correctamente. El build reportó la ruta `/` prerenderizada con 105 KB de First Load JS antes y después; tras separar el shell, el tamaño de la ruta pasó de 2.42 KB a 2.08 KB, sin cambio en el JS inicial compartido. El HTML servido desde la build actual y `/api/health` respondieron HTTP 200. El tamaño de ruta no es una medición Lighthouse ni prueba una mejora visual/de experiencia.

## Análisis de refactorización

### Caso 1 — Navegación repetida en las páginas públicas estáticas

**Dónde aparece:**
- `uis/index.html`, dentro de `<header>`: enlaces de Inicio, Servicios, Talento, Incidencias y Contacto se mantienen en una navegación desktop (`<nav>` con `lg:flex`) y otra navegación mobile (`<details>`), aproximadamente líneas 54–90.
- `uis/application.html`, dentro de su `<header>`: vuelve a declarar dos listas equivalentes para desktop y móvil, con enlaces de Inicio, Servicios, Talento, Contacto e Incidencias, aproximadamente líneas 20–51.

**Por qué es candidata:** el mismo conjunto de destinos, etiquetas y comportamiento responsive se mantiene varias veces, con pequeñas diferencias de orden, clases, `aria-current` y etiquetas accesibles. Eso facilita que una página se quede desactualizada respecto de la otra y multiplica los puntos donde corregir accesibilidad, foco y estilos. También existe duplicación dentro de cada página al escribir por separado las variantes desktop y móvil.

**Abstracción propuesta:** crear un fragmento o plantilla de navegación compartida para las páginas estáticas, con una única fuente de datos de enlaces y propiedades configurables (página activa, enlaces de ancla y etiqueta accesible). Si se conserva HTML estático sin proceso de build, usar una inclusión/plantilla compatible con el servidor existente o una pequeña función de renderizado compartida; evitar introducir un framework solo para este componente. Renderizar una sola lista semántica y adaptar su presentación mediante CSS responsive siempre que el diseño lo permita. Validar que `aria-current="page"`, los nombres de navegación, los destinos relativos y el control de menú móvil se mantengan correctos.

### Caso 2 — Carga asíncrona con estados loading/error y cancelación en React

**Dónde aparece:**
- `uis/talent-pipeline/src/app/page.tsx`, componente `CandidatesList`: `useState` para datos/loading/error/reload y un `useEffect` que carga candidaturas, limpia error, marca loading y usa una bandera `active` para ignorar resultados tras desmontar; el error ofrece reintento incrementando `reloadKey`.
- `uis/talent-pipeline/src/app/backoffice/inventory/orders/page.tsx`, `InventoryOrdersPage`: el mismo ciclo para `getInventoryOrders()`, `loading`, `error`, bandera `active` y `reloadKey`.
- `uis/talent-pipeline/src/app/backoffice/inventory/products/page.tsx`, `InventoryProductsPage`: vuelve a implementar el ciclo equivalente para `getAssets()`, además de su filtrado local.
- El mismo patrón aparece para datos de detalle/notas en `uis/talent-pipeline/src/app/candidates/[id]/page.tsx` y para activos/stock en `uis/talent-pipeline/src/app/backoffice/inventory/orders/inbound/page.tsx` y `outbound/page.tsx`, con requisitos particulares.

**Por qué es candidata:** cada implementación repite la coordinación de estado de carga, borrado de error, protección contra actualizaciones tras desmontar, captura de errores y recarga manual. Las variantes pueden divergir en cleanup o estados accesibles. El patrón es lo bastante común dentro del frontend React para justificar una abstracción, aunque las operaciones específicas y el tratamiento de errores deben permanecer explícitos.

**Abstracción propuesta:** un hook tipado `useAsyncResource<T>(loader, dependencies)` (o `useResourceQuery<T>`) que exponga `{ data, loading, error, reload }`, reinicie estados al solicitar, descarte resultados obsoletos y permita que el llamador convierta errores de dominio en mensajes adecuados. Las páginas conservarían su renderizado de estado vacío/error/resultado y los filtros locales; no se debe mezclar este hook con componentes de presentación ni ocultar la política de errores del dominio. Antes de integrarlo, validar dependencias estables del loader y cubrir cambios de ID, desmontaje, fallos y recarga para evitar closures obsoletos o carreras.

### Caso 3 — Cliente HTTP y presentación de errores en scripts del backoffice estático (candidato adicional)

**Dónde aparece:** `uis/backoffice/incident-manager.js` implementa `requestJson()`, `friendlyApiError()`, `userError()` y `displayError()`; `uis/backoffice/incidents.js` vuelve a interpretar JSON/fallos HTTP con `responseJson()`, `userError()` y mensajes seguros; `uis/backoffice/suppliers.js` repite `responseJson()`, errores HTTP amigables y comprobación de respuestas.

**Por qué es candidata:** estos módulos comparten el tratamiento de respuestas no JSON, errores de red, `Accept: application/json` y mensajes seguros para el usuario, pero contienen políticas específicas por recurso y, actualmente, interpretaciones distintas de códigos como 404. La duplicación puede producir mensajes incoherentes y manejo desigual de errores.

**Abstracción propuesta:** extraer un helper pequeño común (por ejemplo `uis/backoffice/shared/api-client.js`) con una función `requestJson(url, options, { token, mapError })` que configure headers, convierta errores de transporte/respuestas inválidas a un error seguro y permita a cada módulo mapear los códigos/campos específicos. Mantener fuera del helper la validación de esquemas de incidentes/proveedores y no convertir automáticamente cualquier 404 en “registro eliminado” sin verificar el endpoint y el contexto.

## Siguientes pasos para la fase de correcciones

1. Repetir Lighthouse en producción y en perfil limpio (sin extensiones), corrigiendo la emulación de escritorio y guardando los informes comparables.
2. Inspeccionar los diagnósticos detallados de TBT/Performance y confirmar el origen de `noindex` antes de cambiar código o cabeceras.
3. Aplicar correcciones dirigidas de forma incremental y medir de nuevo la misma URL.
4. Extraer e integrar al menos una de las abstracciones anteriores, probar las rutas afectadas y registrar el cambio y las mediciones en `REPORT.md` cuando se complete esa fase.

## Corrección incremental aplicada — `index.html`

- Se sustituyó el script de Tailwind CDN en runtime por una hoja estática compilada/minificada que contiene solo las clases encontradas en `uis/index.html`. El origen de este cambio fue la carga de aproximadamente 1.28 MiB de JavaScript no usado en los informes previos; al inspeccionar sus recursos se comprobó que correspondían a una extensión de Chrome, por lo que esos bytes no se atribuyen a la página. El reemplazo del CDN es una optimización dirigida para no ejecutar el compilador CSS de Tailwind en el navegador, pero el beneficio deberá medirse en un navegador limpio.
- Fuente CSS: `uis/styles/index.css`; configuración de escaneo: `tailwind.config.cjs`; comando reproducible: `npm run build:public-css`. El archivo generado `uis/styles/index.min.css` se ignora en Git, por lo que debe generarse antes de publicar/servir la página.
- No se cambió el contenido, las clases HTML ni el diseño intencionalmente. `index.html` y la hoja CSS respondieron HTTP 200 y con sus tipos de contenido correctos tras seguir la redirección canónica del servidor estático; el HTML servido ya no referencia `cdn.tailwindcss.com`.
- No se pudo verificar el render visual ni obtener capturas/Lighthouse posteriores en este entorno: Chromium instalado por Playwright no inicia porque falta `libatk-1.0.so.0`, y no hay un binario Lighthouse disponible. Por ello no se declara una mejora medida; antes de evaluar el resultado se debe habilitar un navegador funcional, capturar móvil/escritorio y comparar Lighthouse en la misma URL con el perfil limpio.
- `React.lazy()`, `Suspense`, `React.memo()` y spinner no se añadieron: esta página es HTML estático y no contiene cargas asíncronas que justifiquen introducir React o un indicador de carga. Tampoco se agregaron dimensiones de imágenes porque `index.html` no contiene imágenes. Estas decisiones evitan añadir dependencias o alterar el diseño sin una necesidad demostrada.

## Corrección incremental aplicada — `application.html`

- Se reemplazó el script de Tailwind CDN en runtime por `./styles/application.min.css`, generado desde `uis/styles/application.css` con una configuración de escaneo específica (`tailwind.application.config.cjs`). Comando reproducible: `npm run build:application-css`; el artefacto generado se ignora en Git y debe producirse antes de servir/publicar la página.
- No se alteraron textos, estructura, clases, campos ni lógica de formulario; `uis/validation.js` permanece sin cambios. La hoja generada mide 11,696 bytes (frente a 13,868 bytes de la hoja minificada de `index.html`), lo que describe solo el artefacto local y no demuestra por sí mismo una mejora de rendimiento frente al CDN.
- Validación técnica: el HTML servido, `styles/application.min.css` y `validation.js` respondieron HTTP 200; el HTML no contiene referencia a `cdn.tailwindcss.com`; y la hoja compilada incluye selectores esperados para estilos base, errores, menú responsive y foco (`.bg-white`, `.text-red-700`, `lg:hidden`, `focus:ring-2`).
- No se pudo validar el render en navegador ni realizar Lighthouse post-cambio en este entorno porque Chromium de Playwright no inicia por la dependencia Linux `libatk-1.0.so.0` ausente y no hay binario Lighthouse disponible. Por ello no se afirma equivalencia visual validada ni mejora medida. Los informes históricos de application (Desktop 1.00 / Mobile 0.87) siguen sujetos a las limitaciones de perfil/emulación descritas al inicio.
- La lógica del formulario sigue siendo JavaScript vanilla; no se añadieron framework, carga asíncrona, spinner ni cambios visuales ajenos al alcance de optimización.
