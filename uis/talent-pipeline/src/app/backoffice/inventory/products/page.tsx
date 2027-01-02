"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import LogoutButton from "@/components/LogoutButton";
import { attemptDirectStockEdit, configureAssetTelemetry, getAssets, InventoryApiError } from "@/lib/inventory";
import { track } from "@/lib/telemetry";
import type { Asset, AssetCategory, NexovaOffice } from "@/types/inventory";

const categoryLabels: Record<AssetCategory, string> = {
  hardware: "Hardware",
  peripherals: "Periféricos",
  office_supplies: "Material de oficina",
  training_materials: "Material de formación",
};

function getStockStatus(stock: number, minimumStock: number | null): { label: string; className: string } {
  if (stock <= 0) return { label: "Sin stock", className: "inventory-stock inventory-stock-out" };
  if (minimumStock !== null && stock < minimumStock) return { label: "Stock bajo", className: "inventory-stock inventory-stock-low" };
  return { label: "Stock saludable", className: "inventory-stock inventory-stock-healthy" };
}

export default function InventoryProductsPage() {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [officeFilter, setOfficeFilter] = useState<"" | NexovaOffice>("");
  const [categoryFilter, setCategoryFilter] = useState<"" | AssetCategory>("");
  const [reloadKey, setReloadKey] = useState(0);
  const [configuringAssetId, setConfiguringAssetId] = useState<number | null>(null);
  const [configCategory, setConfigCategory] = useState<"" | "training_kit" | "certification" | "onboarding_equipment">("");
  const [configProgramme, setConfigProgramme] = useState("");
  const [configMinimum, setConfigMinimum] = useState("1");
  const [configMessage, setConfigMessage] = useState("");
  const [stockEditAsset, setStockEditAsset] = useState<Asset | null>(null);
  const [requestedStock, setRequestedStock] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const result = await getAssets();
        if (active) setAssets(result);
      } catch (cause) {
        if (active) {
          setError(cause instanceof InventoryApiError
            ? cause.message
            : "No se pudieron cargar los activos. Inténtalo de nuevo.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => { active = false; };
  }, [reloadKey]);

  const filteredAssets = useMemo(() => {
    const query = search.trim().toLocaleLowerCase("es");
    return assets.filter((asset) => {
      const matchesQuery = !query || asset.name.toLocaleLowerCase("es").includes(query) || asset.sku.toLocaleLowerCase("es").includes(query);
      return matchesQuery && (!officeFilter || asset.office === officeFilter) && (!categoryFilter || asset.category === categoryFilter);
    });
  }, [assets, categoryFilter, officeFilter, search]);

  const stockSummary = useMemo(() => assets.reduce(
    (summary, asset) => {
      if (asset.current_stock <= 0) summary.outOfStock += 1;
      else if (asset.minimum_stock !== null && asset.current_stock < asset.minimum_stock) summary.lowStock += 1;
      return summary;
    },
    { lowStock: 0, outOfStock: 0 },
  ), [assets]);

  return (
    <div className="shell">
      <header className="topbar">
        <Link className="brand" href="/">nexova<span>.</span></Link>
        <nav className="nav" aria-label="Navegación del backoffice">
          <Link href="/">Candidaturas</Link>
          <Link href="/account/profile">Mi perfil</Link>
          <Link href="/backoffice/inventory/products" aria-current="page">Activos</Link>
          <Link href="/backoffice/inventory/orders/inbound">Entrada</Link>
          <Link href="/backoffice/inventory/orders/outbound">Salida</Link>
          <Link href="/backoffice/inventory/orders">Historial</Link>
        </nav>
        <div className="user"><span className="user-name">Operaciones</span><LogoutButton /></div>
      </header>

      <main className="container">
        <div className="title-row inventory-title-row">
          <div>
            <p className="eyebrow">Backoffice / Operaciones</p>
            <h1>Activos y stock</h1>
            <p className="lead">Consulta las existencias actuales por activo y oficina.</p>
          </div>
          {!loading && !error && <span className="count">{filteredAssets.length} de {assets.length} activos</span>}
        </div>

        {!loading && !error && (
          <section className="inventory-summary" aria-label="Resumen del inventario">
            <article className="panel inventory-summary-card"><span>Total de activos</span><strong>{assets.length}</strong></article>
            <article className="panel inventory-summary-card"><span>Stock bajo</span><strong className="inventory-summary-low">{stockSummary.lowStock}</strong></article>
            <article className="panel inventory-summary-card"><span>Sin stock</span><strong className="inventory-summary-out">{stockSummary.outOfStock}</strong></article>
          </section>
        )}

        <section className="panel inventory-panel" aria-label="Inventario de activos">
          <div className="filters inventory-filters" aria-label="Filtros de activos">
            <label className="sr-only" htmlFor="asset-search">Buscar por nombre o SKU</label>
            <input
              id="asset-search"
              className="control search"
              type="search"
              placeholder="Buscar activo o SKU…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
            <label className="sr-only" htmlFor="office-filter">Filtrar por oficina</label>
            <select id="office-filter" className="control select" value={officeFilter} onChange={(event) => setOfficeFilter(event.target.value as "" | NexovaOffice)}>
              <option value="">Todas las oficinas</option>
              <option value="Valencia">Valencia</option>
              <option value="Miami">Miami</option>
            </select>
            <label className="sr-only" htmlFor="category-filter">Filtrar por categoría</label>
            <select id="category-filter" className="control select" value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value as "" | AssetCategory)}>
              <option value="">Todas las categorías</option>
              {Object.entries(categoryLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>

          {loading && <div className="state" role="status"><span className="loading-dot" aria-hidden="true" />Cargando activos…</div>}
          {!loading && error && (
            <div className="state inventory-error-state" role="alert">
              <p className="error">{error}</p>
              <button className="secondary-button" type="button" onClick={() => setReloadKey((value) => value + 1)}>Reintentar</button>
            </div>
          )}
          {!loading && !error && filteredAssets.length === 0 && (
            <div className="state" role="status">{assets.length === 0 ? "No hay activos registrados." : "No hay activos que coincidan con los filtros."}</div>
          )}
          {!loading && !error && filteredAssets.length > 0 && (
            <div className="table-wrap inventory-table-wrap" tabIndex={0} aria-label="Tabla desplazable de activos">
              <table className="candidate-table inventory-table">
                <caption className="sr-only">Activos Nexova y stock actual por oficina</caption>
                <thead><tr>
                  <th scope="col">Activo</th>
                  <th scope="col">SKU</th>
                  <th scope="col">Categoría</th>
                  <th scope="col">Oficina</th>
                  <th scope="col">Stock actual</th>
                  <th scope="col">Acciones</th>
                </tr></thead>
                <tbody>
                  {filteredAssets.map((asset) => {
                    const stockStatus = getStockStatus(asset.current_stock, asset.minimum_stock);
                    return (
                      <tr key={asset.id}>
                        <td><span className="inventory-asset-name">{asset.name}</span></td>
                        <td><code className="inventory-sku">{asset.sku}</code></td>
                        <td>{categoryLabels[asset.category]}</td>
                        <td>{asset.office}</td>
                        <td><span className={stockStatus.className} aria-label={`${asset.current_stock} unidades, ${stockStatus.label}`}><strong>{asset.current_stock}</strong><span>{stockStatus.label}</span></span></td>
                        <td>
                          <div className="inventory-actions">
                            <Link className="inventory-action-link" href={`/backoffice/inventory/orders/inbound?assetId=${asset.id}`}>Registrar entrada</Link>
                            <Link className="inventory-action-link" href={`/backoffice/inventory/orders/outbound?assetId=${asset.id}`}>Registrar salida</Link>
                            <button className="inventory-action-link" type="button" onClick={() => {
                              setConfiguringAssetId(asset.id);
                              setConfigCategory(asset.product_category ?? "");
                              setConfigProgramme(asset.programme_id ?? "");
                              setConfigMinimum(String(asset.minimum_stock ?? 1));
                              setConfigMessage("");
                            }}>{asset.product_category && asset.programme_id && asset.minimum_stock !== null ? "Editar dimensiones" : "Configurar evento"}</button>
                            <button className="inventory-action-link" type="button" onClick={() => { setStockEditAsset(asset); setRequestedStock(String(asset.current_stock)); }}>{"Intentar ajuste directo"}</button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          {configuringAssetId !== null && (
            <form className="panel candidate-form inventory-order-form" onSubmit={async (event) => {
              event.preventDefault();
              const target = assets.find((asset) => asset.id === configuringAssetId);
              if (!target) return;
              if (!configCategory) {
                setConfigMessage("Selecciona una categoría de negocio explícitamente.");
                return;
              }
              try {
                const updated = await configureAssetTelemetry(target.id, { product_category: configCategory, programme_id: configProgramme.trim(), minimum_stock: Number(configMinimum) });
                setAssets((current) => current.map((asset) => asset.id === updated.id ? updated : asset));
                setConfigMessage("Dimensiones y mínimo guardados.");
                setConfiguringAssetId(null);
              } catch (cause) {
                setConfigMessage(cause instanceof InventoryApiError ? cause.message : "No se pudo guardar la configuración.");
              }
            }}>
              <h2>Configurar dimensiones de inventario</h2>
              <label>Categoría Nexova<select className="control" required value={configCategory} onChange={(event) => setConfigCategory(event.target.value as typeof configCategory)}><option value="">Selecciona categoría</option><option value="training_kit">Kit de formación</option><option value="certification">Certificación</option><option value="onboarding_equipment">Equipo de onboarding</option></select></label>
              <label>Programa o área (ID estable)<input className="control" required maxLength={100} value={configProgramme} onChange={(event) => setConfigProgramme(event.target.value)} /></label>
              <label>Stock mínimo configurado<input className="control" type="number" min="1" step="1" required value={configMinimum} onChange={(event) => setConfigMinimum(event.target.value)} /></label>
              {configMessage && <p role="status">{configMessage}</p>}
              <button className="primary-button" type="submit">Guardar configuración</button>
              <button className="secondary-button" type="button" onClick={() => setConfiguringAssetId(null)}>Cancelar</button>
            </form>
          )}
          {stockEditAsset && (
            <form className="panel candidate-form inventory-order-form" onSubmit={async (event) => {
              event.preventDefault();
              try {
                await attemptDirectStockEdit(stockEditAsset.id, Number(requestedStock));
                setConfigMessage("La API aceptó la edición inesperadamente; revisar configuración.");
              } catch (cause) {
                if (cause instanceof InventoryApiError && cause.status === 409 && cause.code === "direct_edit_not_allowed" && typeof cause.stockBefore === "number" && stockEditAsset.product_id && stockEditAsset.product_category && stockEditAsset.programme_id) {
                  track("direct_stock_edit_rejected", {
                    office: stockEditAsset.office.toLowerCase(), product_id: stockEditAsset.product_id,
                    product_category: stockEditAsset.product_category, programme_id: stockEditAsset.programme_id,
                    quantity: Number(requestedStock), currency: stockEditAsset.office === "Valencia" ? "EUR" : "USD",
                    stock_before: cause.stockBefore,
                    rejection_reason: "direct_edit_not_allowed",
                  });
                }
                setConfigMessage(cause instanceof InventoryApiError ? cause.message : "La edición directa fue rechazada.");
              }
            }}>
              <h2>Intento de edición directa</h2>
              <p>Esta operación está prohibida; se registrará el rechazo devuelto por la API.</p>
              <label>Stock solicitado<input className="control" type="number" min="0" step="1" required value={requestedStock} onChange={(event) => setRequestedStock(event.target.value)} /></label>
              {configMessage && <p role="status">{configMessage}</p>}
              <button className="primary-button" type="submit">Enviar intento y registrar rechazo</button>
              <button className="secondary-button" type="button" onClick={() => setStockEditAsset(null)}>Cancelar</button>
            </form>
          )}
        </section>
      </main>
    </div>
  );
}
