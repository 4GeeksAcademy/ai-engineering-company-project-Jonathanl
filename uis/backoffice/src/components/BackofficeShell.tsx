import { BackofficeDashboardClient } from "@/components/BackofficeDashboardClient";

export function BackofficeShell() {
  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="sidebar-brand">
          Nexova Backoffice
          <small>Operaciones internas</small>
        </div>
        <nav className="sidebar-nav" aria-label="Navegación interna">
          <a href="#resumen" className="active" data-telemetry-section="reports">
            Panel general
          </a>
          <a href="#acceso" data-telemetry-section="users">Autenticación</a>
          <a href="#modulos" data-telemetry-section="other">Módulos activos</a>
          <a href="/backend/docs" target="_blank" rel="noreferrer">
            API Docs (FastAPI)
          </a>
        </nav>
      </aside>

      <main className="content">
        <BackofficeDashboardClient />

        <section id="modulos" className="card">
          <h2>Módulos y rutas disponibles</h2>
          <p>
            Todas las llamadas del navegador pasan por el proxy interno de Next.js hacia el
            servicio Docker del backend sin depender de direcciones locales fijas.
          </p>
          <ul className="list">
            <li>
              <strong>Autenticación y perfiles:</strong> /auth/login, /auth/me, /users, /profiles
            </li>
            <li>
              <strong>Gestor de incidencias:</strong> /api/incidents, /api/incidents/summary y
              análisis CSV
            </li>
            <li>
              <strong>Proveedores:</strong> /api/suppliers
            </li>
            <li>
              <strong>Inventario:</strong> /inventory/products
            </li>
          </ul>
        </section>
      </main>
    </div>
  );
}
