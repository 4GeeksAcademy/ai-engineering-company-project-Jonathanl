"""Pydantic schemas for inventory API requests and responses."""

from datetime import datetime
from typing import Annotated, Literal, Optional, Union
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


AssetCategory = Literal["hardware", "peripherals", "office_supplies", "training_materials"]
NexovaOffice = Literal["Valencia", "Miami"]
TelemetryProductCategory = Literal["training_kit", "certification", "onboarding_equipment"]


# ============================================================================
# ASSET Schemas
# ============================================================================

class AssetRequest(BaseModel):
    """Schema para crear un nuevo Asset."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(..., min_length=1, description="Nombre del activo")
    sku: str = Field(..., min_length=1, description="Código SKU único")
    category: AssetCategory = Field(..., description="hardware | peripherals | office_supplies | training_materials")
    office: NexovaOffice = Field(..., description="Valencia o Miami")
    product_category: TelemetryProductCategory | None = None
    programme_id: str | None = Field(default=None, min_length=1, max_length=100)
    minimum_stock: int | None = Field(default=None, ge=1)


class AssetResponse(BaseModel):
    """Schema para respuestas de Asset con stock calculado."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str
    category: str
    office: str
    current_stock: int = Field(description="Calculado: SUM(entries) - SUM(exits)")
    product_id: str | None
    product_category: TelemetryProductCategory | None
    programme_id: str | None
    minimum_stock: int | None


class AssetTelemetryConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_category: TelemetryProductCategory
    programme_id: str = Field(min_length=1, max_length=100)
    minimum_stock: int = Field(ge=1)


class InventorySupplierResponse(BaseModel):
    id: UUID
    name: str

# ============================================================================
# ASSET ENTRY (Inbound) Schemas
# ============================================================================

class AssetEntryRequest(BaseModel):
    """Schema para registrar una entrada de activos (compra/entrega)."""
    model_config = ConfigDict(extra="forbid")
    asset_id: int = Field(..., gt=0, description="ID del activo")
    quantity: int = Field(..., gt=0, description="Cantidad recibida")
    supplier_id: UUID
    unit_cost: float = Field(..., ge=0)
    office: NexovaOffice = Field(..., description="Valencia o Miami")


class DirectStockEditRequest(BaseModel):
    """Forbidden direct stock target; accepted only to return a controlled rejection."""
    model_config = ConfigDict(extra="forbid")
    asset_id: int = Field(gt=0)
    quantity: int = Field(ge=0)


class AssetMovementResponse(BaseModel):
    """Confirmación compacta de movimiento; omite FK y usuario interno."""
    id: int
    quantity: int
    asset_name: str


class KitCostVarianceProperties(BaseModel):
    """Allowlisted business properties for an approved cost-variance alert."""
    model_config = ConfigDict(extra="forbid")
    office: Literal["valencia", "miami"]
    product_id: str = Field(min_length=1)
    product_category: TelemetryProductCategory
    programme_id: str = Field(min_length=1)
    quantity: int = Field(ge=1)
    currency: Literal["EUR", "USD"]
    order_id: str = Field(min_length=1)
    supplier_id: str = Field(min_length=1)
    unit_cost: float = Field(ge=0)
    historical_unit_cost: float = Field(gt=0)
    variance_percent: float
    threshold_percent: float = Field(ge=0)


class AssetEntryResponse(AssetMovementResponse):
    order_id: str
    office: NexovaOffice
    quantity: int
    product_id: str | None
    product_category: TelemetryProductCategory | None
    programme_id: str | None
    supplier_id: UUID | None
    unit_cost: float | None
    kit_cost_variance: KitCostVarianceProperties | None = None


# ============================================================================
# ASSET EXIT (Outbound) Schemas
# ============================================================================

class AssetExitRequest(BaseModel):
    """Schema para registrar una salida de activos (asignación/consumo)."""
    model_config = ConfigDict(extra="forbid")
    asset_id: int = Field(..., gt=0, description="ID del activo")
    quantity: int = Field(..., gt=0, description="Cantidad asignada/consumida")
    exit_type: Literal["allocation", "consumption"] = Field(..., description="allocation o consumption")
    assigned_to: Optional[str] = Field(
        default=None,
        description="Nombre/ID del empleado si exit_type=allocation. NULL si consumption."
    )
    office: NexovaOffice = Field(..., description="Valencia o Miami")

    @model_validator(mode="after")
    def validate_assigned_to(self):
        """Valida que assigned_to sea coherente con exit_type."""
        if self.exit_type == "allocation" and not self.assigned_to:
            raise ValueError("assigned_to es obligatorio cuando exit_type es 'allocation'")
        if self.exit_type == "consumption" and self.assigned_to:
            raise ValueError("assigned_to debe ser NULL cuando exit_type es 'consumption'")
        return self


class AssetExitResponse(AssetMovementResponse):
    order_id: str
    product_id: str | None
    product_category: TelemetryProductCategory | None
    programme_id: str | None
    stock_before: int
    stock_after: int
    minimum_stock: int | None
    office: NexovaOffice
    exit_type: Literal["allocation", "consumption"]


class OrderAssetResponse(BaseModel):
    name: str
    sku: str


class InventoryOrderBase(BaseModel):
    id: int
    type: Literal["entry", "exit"]
    quantity: int
    office: str
    created_at: datetime
    asset: OrderAssetResponse


class InventoryEntryOrderResponse(InventoryOrderBase):
    type: Literal["entry"]
    supplier: str


class InventoryExitOrderResponse(InventoryOrderBase):
    type: Literal["exit"]
    exit_type: Literal["allocation", "consumption"]
    assigned_to: Optional[str]


# ============================================================================
# Combined Schemas for GET /inventory/orders
# ============================================================================

OrderResponse = Annotated[
    Union[InventoryEntryOrderResponse, InventoryExitOrderResponse],
    Field(discriminator="type"),
]
