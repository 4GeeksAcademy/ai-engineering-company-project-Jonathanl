import { validProperties } from "../src/lib/telemetry";

describe("inventory telemetry allowlist", () => {
  it("accepts a complete inbound payload", () => {
    expect(validProperties("inbound_order_created", {
      office: "valencia", product_id: "opaque-id", product_category: "training_kit",
      programme_id: "program-1", quantity: 2, currency: "EUR", order_id: "order-1",
      supplier_id: "opaque-supplier-id", unit_cost: 12.5, total_cost: 25,
    })).toBe(true);
  });

  it("rejects unexpected personal data and invalid currency", () => {
    expect(validProperties("outbound_order_created", {
      office: "valencia", product_id: "opaque-id", product_category: "training_kit",
      programme_id: "program-1", quantity: 1, currency: "USD", order_id: "order-1",
      delivery_type: "allocation", assigned_to: "person",
    })).toBe(false);
  });

  it("requires a strict downward stock crossing", () => {
    expect(validProperties("stock_threshold_triggered", {
      office: "miami", product_id: "opaque-id", product_category: "certification",
      programme_id: "program-1", quantity: 4, currency: "USD", stock_before: 5,
      minimum_stock: 5, triggering_order_id: "order-2",
    })).toBe(true);
  });

  it("accepts only the documented rejection reason", () => {
    expect(validProperties("direct_stock_edit_rejected", {
      office: "valencia", product_id: "opaque-id", product_category: "training_kit",
      programme_id: "program-1", quantity: 10, currency: "EUR", stock_before: 3,
      rejection_reason: "direct_edit_not_allowed",
    })).toBe(true);
  });

  it("accepts kit cost variance only when the signed calculation exceeds threshold", () => {
    expect(validProperties("kit_cost_variance_detected", {
      office: "valencia", product_id: "product-1", product_category: "training_kit",
      programme_id: "program-1", quantity: 2, currency: "EUR", order_id: "entry-1",
      supplier_id: "opaque-supplier-id", unit_cost: 12, historical_unit_cost: 10,
      variance_percent: 20, threshold_percent: 10,
    })).toBe(true);

    expect(validProperties("kit_cost_variance_detected", {
      office: "valencia", product_id: "product-1", product_category: "training_kit",
      programme_id: "program-1", quantity: 2, currency: "EUR", order_id: "entry-1",
      supplier_id: "opaque-supplier-id", unit_cost: 10.5, historical_unit_cost: 10,
      variance_percent: 5, threshold_percent: 10,
    })).toBe(false);
  });
});
