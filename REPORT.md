# Reporte de optimización — Nexova

## Dashboard del backoffice

### Cambio realizado

- Se separó el contenido estático del dashboard en `BackofficeShell` (Server Component) y su parte interactiva en `BackofficeDashboardClient` (Client Component).
- Se extrajo el componente reutilizable `MetricCard` para las tarjetas de Incidencias, Proveedores e Inventario.
- Se preservaron el texto, las clases visuales y la lógica funcional de autenticación, health check y carga de métricas.

### Validación técnica

- `npm run build`: correcto.
- `npm run typecheck`: correcto.
- La ruta principal y `/api/health` respondieron HTTP 200 al servir la build en producción local.
- Next.js reportó para `/` un tamaño de ruta de 2.42 KB antes y 2.08 KB después; First Load JS permaneció en 105 KB (103 KB compartidos). Es una diferencia de build, no debe interpretarse como reducción confirmada en métricas Lighthouse.

### Lighthouse posterior

El usuario informó los siguientes resultados de una ejecución en ventana incógnito:

| Modo | Performance | Accessibility | Best Practices | SEO | FCP | LCP | TBT | CLS | Speed Index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Escritorio | 100 | 100 | 100 | 60 | 0.2 s | 0.3 s | 0 ms | 0 | 0.3 s |
| Móvil | 99 | 100 | 100 | 60 | 0.9 s | 1.1 s | 110 ms | 0 | 0.9 s |

El usuario confirmó que las puntuaciones de Lighthouse de las tres páginas son exactamente las mismas en el entorno `build + start`. No se modifica ninguno de los valores de métricas registrados; esta confirmación únicamente actualiza el contexto de despliegue. Las puntuaciones de `index.html` y `application.html` permanecen documentadas en `AUDIT.md`.

### Comparación con la línea base archivada

| Modo | Performance antes → después | FCP antes → después | LCP antes → después | TBT antes → después | CLS antes → después |
|---|---:|---:|---:|---:|---:|
| Escritorio | 100 → 100 | 260 ms → 200 ms | 292 ms → 300 ms | 1 ms → 0 ms | 0.0000766 → 0 |
| Móvil | 93 → 99 | 961 ms → 900 ms | 1122 ms → 1100 ms | 332 ms → 110 ms | 0 → 0 |

**Advertencia importante:** la comparación anterior es orientativa, no causal ni reproducible. Los JSON iniciales (`audit/before/dashboard-desktop.json` y `audit/before/dashboard-mobil.json`) contenían JavaScript de `chrome-extension://nmmicjeknamkfloonkhhcjmomieiodli`; el ahorro estimado de 1,286 KiB provenía de esa extensión, no del dashboard. Además, ambos informes declaraban `mobile: true` y viewport 412×823, incluso el archivo etiquetado como escritorio. Debe repetirse la medición antes/después en la misma URL de producción, con emulación correcta y perfil limpio, idealmente archivando ambos JSON.

### Valoración

La puntuación móvil informada mejora 6 puntos, el TBT baja 222 ms y FCP/LCP/Speed Index mejoran ligeramente, mientras escritorio permanece en 100 de Performance y conserva métricas muy rápidas. Sin informes comparables, estos cambios no se pueden atribuir al refactor; la mayor contribución de esta tarea es la separación del shell estático y la reutilización de `MetricCard`, no una reducción demostrada del JavaScript compartido, que continúa en 105 KB.

## Otras vistas

Las optimizaciones de `index.html` y `application.html` están registradas en `AUDIT.md`. Según la confirmación del usuario, sus puntuaciones no cambian al medir con `build + start`; no se añaden cifras ni se alteran las ya registradas.
