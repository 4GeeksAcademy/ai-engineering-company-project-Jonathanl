export type AssetCategory =
  | "hardware"
  | "peripherals"
  | "office_supplies"
  | "training_materials";

export type NexovaOffice = "Valencia" | "Miami";
export type ExitType = "allocation" | "consumption";

/** Activo Nexova; current_stock se calcula en el backend y nunca se modifica directamente. */
export type Asset = {
  id: number;
  name: string;
  sku: string;
  category: AssetCategory;
  office: NexovaOffice;
  current_stock: number;
  product_id: string | null;
  product_category: "training_kit" | "certification" | "onboarding_equipment" | null;
  programme_id: string | null;
  minimum_stock: number | null;
};

export type InventorySupplier = { id: string; name: string };

export type AssetEntryCreate = {
  asset_id: number;
  quantity: number;
  supplier_id: string;
  unit_cost: number;
  office: NexovaOffice;
};

export type AssetMovementConfirmation = {
  id: number;
  quantity: number;
  asset_name: string;
};

export type AssetEntry = AssetMovementConfirmation & {
  order_id: string;
  office: NexovaOffice;
  product_id: string | null;
  product_category: Asset["product_category"];
  programme_id: string | null;
  supplier_id: string | null;
  unit_cost: number | null;
  kit_cost_variance: KitCostVarianceProperties | null;
};

export type KitCostVarianceProperties = {
  office: "valencia" | "miami";
  product_id: string;
  product_category: NonNullable<Asset["product_category"]>;
  programme_id: string;
  quantity: number;
  currency: "EUR" | "USD";
  order_id: string;
  supplier_id: string;
  unit_cost: number;
  historical_unit_cost: number;
  variance_percent: number;
  threshold_percent: number;
};

export type AssetExitCreate = {
  asset_id: number;
  quantity: number;
  exit_type: ExitType;
  assigned_to: string | null;
  office: NexovaOffice;
};

export type AssetExit = AssetMovementConfirmation & {
  order_id: string;
  product_id: string | null;
  product_category: Asset["product_category"];
  programme_id: string | null;
  stock_before: number;
  stock_after: number;
  minimum_stock: number | null;
  office: NexovaOffice;
  exit_type: ExitType;
};

export type InventoryEntryOrder = {
  id: number;
  type: "entry";
  quantity: number;
  office: NexovaOffice;
  created_at: string;
  asset: Pick<Asset, "name" | "sku">;
  supplier: string;
  exit_type?: never;
  assigned_to?: never;
};

export type InventoryExitOrder = {
  id: number;
  type: "exit";
  quantity: number;
  office: NexovaOffice;
  created_at: string;
  asset: Pick<Asset, "name" | "sku">;
  exit_type: ExitType;
  assigned_to: string | null;
  supplier?: never;
};

/** Movimiento devuelto por GET /inventory/orders, discriminado por type. */
export type InventoryOrder = InventoryEntryOrder | InventoryExitOrder;
