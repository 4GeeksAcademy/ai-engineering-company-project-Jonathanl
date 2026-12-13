# Inventario: migraciones manuales

`0001_inventory_telemetry_dimensions.sql` es una migración PostgreSQL aditiva para instalar las columnas de dimensiones de telemetría del inventario. **No se ejecuta automáticamente ni fue aplicada** como parte de este cambio.

Antes de ejecutarla, el responsable de base de datos debe revisar compatibilidad con los nombres físicos de tablas de SQLModel (`asset` y `assetentry`), respaldar la base, probar en staging y ejecutarla en una ventana aprobada. No editar `.env.local` ni intentar conectar desde este cambio.

Las filas existentes quedan con dimensiones nulas deliberadamente. Configurar IDs de producto y dimensiones de negocio explícitamente desde la interfaz; no inferir categoría, programa, proveedor, costo ni umbral desde datos legacy.
