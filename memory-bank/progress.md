# Estado del proyecto

## Estado actual

Última actualización: 2026-11-13.

- Contexto de negocio de Nexova documentado en `BRIEFING.md`; `memory-bank/projectbrief.md` resume el modelo, problemas, usuarios y cautelas.
- `memory-bank/techContext.md` registra el stack y la arquitectura observados en el código, configuración y READMEs; distingue las capacidades actuales de las necesidades futuras.
- El repositorio contiene una API FastAPI en `services/api/`, interfaces estáticas/backoffice y una aplicación Next.js de pipeline de candidaturas en `uis/talent-pipeline/`.
- La propuesta de agente de selección está en `company-choice.md`; la skill `.agents/skills/evaluate-candidate-fit/SKILL.md` describe una evaluación ficticia y explicable con revisión humana.
- `AGENTS.md` define la lectura inicial del banco, las reglas de trabajo, el proceso ordenado antes del commit y los límites que requieren aprobación. `.agents/rules/nexova-development.md` se aplica al repositorio completo.
- Las ubicaciones previstas de aplicaciones son `uis/website/` (sitio público), `uis/backoffice/` (aplicación interna separada) y `services/` (APIs/servicios); documentarlas no significa que se estén creando como parte de esta tarea.

## Siguientes pasos

1. Revisar la integración de la interfaz en el backoffice y capturar las pantallas solicitadas cuando se disponga del entorno visual.
2. Para cambios futuros, seguir el flujo de `AGENTS.md`, consultar los README del área y ejecutar las validaciones pertinentes.
3. Seguir las instrucciones de entrega de `jinstrucciones.md` si el desarrollador solicita preparar commit/PR. No asumir que la rama actual está publicada ni abrir PR sin autorización.

## Trabajo del gestor de incidencias

- `services/api/incident_models.py` define `IncidentCreate` con los campos obligatorios y enumeraciones del briefing, y `Incident` añade UUID y timestamps UTC autogenerados.
- `packages/shared/incident_csv.py` centraliza la validación de filas del CSV; el analizador existente y `scripts/seed_incidents.py` importan la misma función.
- `scripts/seed_incidents.py` transforma el histórico, inserta filas válidas en TinyDB e impide duplicados por `ticket_id`; cuando falta ese valor, usa `title + created_at` como clave. Los duplicados de fallback dentro del CSV se descartan. La validación compartida permite esta ausencia solo a petición del seed, por lo que el analizador conserva el requisito de `ticket_id`.
- `services/api/tests/test_seed_incidents.py` verifica mapeos y fechas, idempotencia por ambas claves y conteos esperados del CSV (96 válidas, 4 inválidas) en una base temporal.
- El startup local de FastAPI carga automáticamente el CSV histórico de incidencias mediante el seed idempotente; se puede activar explícitamente para bases personalizadas con `create_app(..., seed_incidents_on_startup=True)`. El resumen y las filas rechazadas se registran sin volcar contenido de los tickets.
- El seed usa `data/runtime/suppliers.json` por defecto para compartir la base local existente, y acepta `--db` para pruebas aisladas.
- Para ejecutar pytest en este entorno se añadió el root del monorepo a `sys.path` en `services/api/tests/conftest.py`.
- `services/api/incident_routes.py` implementa creación, consulta, filtros, transiciones de estado y métricas; `IncidentStore` se inicializa sobre la base TinyDB de la aplicación.
- Las rutas del gestor requieren autenticación como el resto de los endpoints de negocio. Las validaciones tienen respuestas `400` con campo y mensaje; identificadores inexistentes responden `404`; el handler global de excepciones evita exponer trazas.
- `services/api/tests/test_incident_routes.py` cubre el CRUD, filtros, transiciones, errores y resumen vacío/no vacío. La suite completa `PYTHONDONTWRITEBYTECODE=1 pytest -q -p no:cacheprovider services/api/tests` finalizó con 81 pruebas aprobadas.
- `uis/backoffice/incidents.html` y `incident-manager.js` integran inicio de sesión, registro, listado filtrable, actualización de estado con reversión visual, y panel de métricas. El token se mantiene en memoria de página, no en almacenamiento persistente; el analizador CSV existente utiliza ese mismo token.
- Las sedes, categorías, estados y orígenes se presentan con etiquetas del briefing. Se añadieron estados de carga/error/vacío y mensajes comprensibles sin exponer errores técnicos del servidor.

## Pendiente / no verificado

- No se generaron capturas de pantalla; falta una revisión visual en navegador con la API y una cuenta autenticada.
- No se ha creado commit, hecho push ni abierto una Pull Request.
- El trabajo de esta tarea no implementa las aplicaciones futuras ni el agente de selección como producto.

## Optimización de caché y renderizado (2026-12-04)

- Se instrumentaron latencias HTTP en `services/api/app.py`; el log registra método, path sin query string, status y duración.
- Se añadió `scripts/benchmark_inventory_cache.py`, que solo trabaja sobre una nueva SQLite dentro del directorio temporal y genera datos sintéticos de inventario.
- `GET /inventory/products` y `GET /inventory/orders` tienen TTL local de 30 s y 15 s, respectivamente. Las claves incluyen identidad del engine y UUID del usuario. Escrituras de producto y movimientos invalidan ambas cachés; detalle del activo no se cachea para evitar stock desactualizado en UI.
- Benchmark con 200 activos y 1.000 entradas/salidas: products miss 114,08 ms mediana / 155,77 ms p95 y hit 3,87 / 8,31 ms; orders miss 570,56 / 756,19 ms y hit 37,35 / 58,90 ms. Son datos sintéticos de TestClient, no producción.
- `uis/talent-pipeline` difiere `CandidateTable` y `CandidateNotes`; la carga de notas espera una acción del usuario. El resumen de stock usa un único `useMemo` con `[assets]`.
- `CACHING_REPORT.md` documenta decisiones y revisión estimada de las 30 rutas de negocio. No hay métricas de frecuencia agregada en producción.
- Validación: backend 126 tests aprobados; frontend typecheck, 6 tests y build pasaron. La instalación npm reportó 21 findings de auditoría que no fueron auto-arreglados.
- Limitación: las cachés son por proceso; invalidación entre múltiples workers no está implementada. No se ha hecho commit/PR.
