"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import LogoutButton from "@/components/LogoutButton";
import { createAssetEntry, getAssets, getInventorySuppliers, InventoryApiError } from "@/lib/inventory";
import { track } from "@/lib/telemetry";
import type { Asset, InventorySupplier, NexovaOffice } from "@/types/inventory";

const offices: NexovaOffice[] = ["Valencia", "Miami"];

export default function InventoryInboundPage() {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [suppliers, setSuppliers] = useState<InventorySupplier[]>([]);
  const [assetsLoading, setAssetsLoading] = useState(true);
  const [assetsError, setAssetsError] = useState("");
  const [assetId, setAssetId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [supplierId, setSupplierId] = useState("");
  const [unitCost, setUnitCost] = useState("");
  const [office, setOffice] = useState<NexovaOffice>("Valencia");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [success, setSuccess] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    async function loadAssets() {
      setAssetsLoading(true);
      setAssetsError("");
      try {
        const [result, supplierOptions] = await Promise.all([getAssets(), getInventorySuppliers()]);
        if (!active) return;
        setAssets(result);
        setSuppliers(supplierOptions);
        const requestedAssetId = new URLSearchParams(window.location.search).get("assetId");
        if (requestedAssetId && result.some((asset) => String(asset.id) === requestedAssetId)) {
          setAssetId(requestedAssetId);
          const selected = result.find((asset) => String(asset.id) === requestedAssetId);
          if (selected) setOffice(selected.office);
        }
      } catch (cause) {
        if (active) setAssetsError(cause instanceof InventoryApiError ? cause.message : "No se pudieron cargar los activos. Inténtalo de nuevo.");
      } finally {
        if (active) setAssetsLoading(false);
      }
    }
    void loadAssets();
    return () => { active = false; };
  }, [reloadKey]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitError("");
    setSuccess("");
    const selected = assets.find((asset) => String(asset.id) === assetId);
    if (!selected) {
      setSubmitError("Selecciona un activo de la lista.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createAssetEntry({
        asset_id: Number(assetId),
        quantity: Number(quantity),
        supplier_id: supplierId,
        unit_cost: Number(unitCost),
        office,
      });
      if (created.product_id && created.product_category && created.programme_id && created.supplier_id && created.unit_cost !== null) {
        const currency = created.office === "Valencia" ? "EUR" : "USD";
        track("inbound_order_created", {
          office: created.office.toLowerCase(), product_id: created.product_id,
          product_category: created.product_category, programme_id: created.programme_id,
          quantity: created.quantity, currency, order_id: created.order_id,
          supplier_id: created.supplier_id, unit_cost: created.unit_cost,
          total_cost: created.unit_cost * created.quantity,
        });
      }
      if (created.kit_cost_variance) {
        track("kit_cost_variance_detected", created.kit_cost_variance);
      }
      setSuccess(`Entrada registrada correctamente: ${created.quantity} unidades de ${created.asset_name}.`);
      setAssetId("");
      setQuantity("");
      setSupplierId("");
      setUnitCost("");
      setOffice("Valencia");
    } catch (cause) {
      setSubmitError(cause instanceof InventoryApiError ? cause.message : "No se pudo registrar la entrada. Inténtalo de nuevo.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="shell">
      <header className="topbar">
        <Link className="brand" href="/">nexova<span>.</span></Link>
        <nav className="nav" aria-label="Navegación del backoffice">
          <Link href="/">Candidaturas</Link>
          <Link href="/account/profile">Mi perfil</Link>
          <Link href="/backoffice/inventory/products">Activos</Link>
          <Link href="/backoffice/inventory/orders/inbound" aria-current="page">Entrada</Link>
          <Link href="/backoffice/inventory/orders/outbound">Salida</Link>
          <Link href="/backoffice/inventory/orders">Historial</Link>
        </nav>
        <div className="user"><span className="user-name">Operaciones</span><LogoutButton /></div>
      </header>

      <main className="container">
        <div className="title-row inventory-title-row">
          <div>
            <p className="eyebrow">Backoffice / Operaciones</p>
            <h1>Registrar entrada de activos</h1>
            <p className="lead">Registra una compra o entrega recibida por Nexova.</p>
          </div>
          <Link className="inventory-action-link" href="/backoffice/inventory/products">Volver a activos</Link>
        </div>

        <form className="panel candidate-form inventory-order-form" onSubmit={handleSubmit}>
          {assetsError && <div className="inventory-form-feedback" role="alert"><p className="feedback-error">{assetsError}</p><button className="secondary-button" type="button" onClick={() => setReloadKey((value) => value + 1)}>Reintentar carga de activos</button></div>}
          <div className="form-grid">
            <div className="form-field form-field-wide">
              <label htmlFor="inbound-asset">Activo <span aria-hidden="true">*</span></label>
              <select id="inbound-asset" className="control" required value={assetId} disabled={assetsLoading || Boolean(assetsError)} onChange={(event) => {
                const nextId = event.target.value;
                setAssetId(nextId);
                const selected = assets.find((asset) => String(asset.id) === nextId);
                if (selected) setOffice(selected.office);
                setSubmitError("");
                setSuccess("");
              }}>
                <option value="">{assetsLoading ? "Cargando activos…" : "Selecciona un activo"}</option>
                {assets.map((asset) => <option key={asset.id} value={asset.id}>{asset.name} · {asset.sku} · {asset.office}</option>)}
              </select>
              {assets.length === 0 && !assetsLoading && !assetsError && <span className="form-hint">No hay activos disponibles para registrar una entrada.</span>}
            </div>
            <div className="form-field">
              <label htmlFor="inbound-quantity">Cantidad recibida <span aria-hidden="true">*</span></label>
              <input id="inbound-quantity" className="control" type="number" min="1" step="1" required inputMode="numeric" value={quantity} onChange={(event) => { setQuantity(event.target.value); setSubmitError(""); setSuccess(""); }} />
            </div>
            <div className="form-field">
              <label htmlFor="inbound-office">Oficina receptora <span aria-hidden="true">*</span></label>
              <select id="inbound-office" className="control" required value={office} onChange={(event) => setOffice(event.target.value as NexovaOffice)}>
                {offices.map((item) => <option key={item} value={item}>{item}</option>)}
              </select>
            </div>
            <div className="form-field form-field-wide">
              <label htmlFor="inbound-supplier">Proveedor <span aria-hidden="true">*</span></label>
              <select id="inbound-supplier" className="control" required value={supplierId} onChange={(event) => { setSupplierId(event.target.value); setSubmitError(""); setSuccess(""); }}>
                <option value="">Selecciona proveedor</option>
                {suppliers.map((supplierOption) => <option key={supplierOption.id} value={supplierOption.id}>{supplierOption.name}</option>)}
              </select>
            </div>
            <div className="form-field">
              <label htmlFor="inbound-unit-cost">Costo unitario <span aria-hidden="true">*</span></label>
              <input id="inbound-unit-cost" className="control" type="number" min="0" step="0.01" required inputMode="decimal" value={unitCost} onChange={(event) => { setUnitCost(event.target.value); setSubmitError(""); setSuccess(""); }} />
            </div>
          </div>
          {submitError && <p className="feedback-error inventory-form-feedback" role="alert">{submitError}</p>}
          {success && <p className="feedback-success inventory-form-feedback" role="status">{success}</p>}
          <div className="form-actions">
            <Link className="secondary-button" href="/backoffice/inventory/products">Cancelar</Link>
            <button className="primary-button" type="submit" disabled={submitting || assetsLoading || Boolean(assetsError) || assets.length === 0}>{submitting ? "Registrando entrada…" : "Registrar entrada"}</button>
          </div>
        </form>
      </main>
    </div>
  );
}
