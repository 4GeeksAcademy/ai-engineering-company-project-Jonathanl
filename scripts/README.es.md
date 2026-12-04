# Carpeta `scripts`

Esta carpeta contiene **scripts auxiliares** del monorepo: automatizaciones de desarrollo, utilidades de mantenimiento, tareas repetitivas (setup, lint, migraciones, generación de datos, etc.) y tooling interno.

- **Propósito principal**: agrupar herramientas de soporte que no pertenecen a una app/agente/pipeline específico, pero facilitan el trabajo del equipo.
- **Recomendación**: documenta cada script (qué hace, parámetros, requisitos, ejemplos de uso) y procura que sean reproducibles (y seguros) en distintos entornos.

## Seed del histórico de incidencias

`seed_incidents.py` valida el CSV histórico con las reglas compartidas desde
`packages/shared/incident_csv.py`, transforma estados, categorías, título y
fecha al modelo de incidencias y asigna `origin=customer` y `branch=central`.
Los `ticket_id` duplicados se descartan como inválidos. Si falta la columna o
el valor de `ticket_id`, el seed usa `title + created_at` como clave de
idempotencia; también descarta claves fallback repetidas dentro del CSV.
Ejecuciones sucesivas no duplican registros ya insertados. Las filas inválidas
se resumen al final sin imprimir emails ni otros datos de cada ticket. El
analizador mantiene su validación estricta de `ticket_id`.

Desde la raíz del repositorio:

```bash
python scripts/seed_incidents.py
python scripts/seed_incidents.py ruta/al/historico.csv --db /tmp/incidents-test.json
```

La base por defecto es `data/runtime/suppliers.json`, compartida con la API
local; `--db` permite elegir otra ruta, por ejemplo para pruebas aisladas.

## Benchmark local de inventario

`benchmark_inventory_cache.py` genera activos y movimientos sintéticos variados
en una base SQLite nueva bajo el directorio temporal del sistema. Después mide
la latencia HTTP mediana y p95 de `GET /inventory/products` y
`GET /inventory/orders`, antes y después de insertar los datos. Usa un usuario
sintético y no se conecta a Supabase. Rechaza rutas de base SQLite o TinyDB que
ya existan; usa nombres nuevos para cada ejecución.

Desde la raíz del repositorio y con el entorno virtual instalado:

```bash
.venv/bin/python scripts/benchmark_inventory_cache.py \
	--db-path /tmp/nexova-inventory-benchmark-run1.sqlite3 \
	--assets 200 --entries 1000 --exits 1000 --repetitions 15
```

La carga predeterminada contiene 200 activos, 1.000 entradas y 1.000 salidas.
Las mediciones son sintéticas y locales; incluyen el overhead de TestClient y
middleware, y no representan tráfico de producción ni garantizan el mismo
rendimiento en otro entorno. La base y el archivo TinyDB acompañante
`*-runtime.json` permanecen en `/tmp` para su inspección o eliminación
explícita tras la prueba.
