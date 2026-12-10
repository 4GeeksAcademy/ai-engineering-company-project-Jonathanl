"""Pydantic schemas for inventory API requests and responses."""

from datetime import datetime
from typing import Annotated, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator


AssetCategory = Literal["hardware", "peripherals", "office_supplies", "training_materials"]
NexovaOffice = Literal["Valencia", "Miami"]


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


class AssetResponse(BaseModel):
    """Schema para respuestas de Asset con stock calculado."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str
    category: str
    office: str
    current_stock: int = Field(description="Calculado: SUM(entries) - SUM(exits)")

# ============================================================================
# ASSET ENTRY (Inbound) Schemas
# ============================================================================

class AssetEntryRequest(BaseModel):
    """Schema para registrar una entrada de activos (compra/entrega)."""
    model_config = ConfigDict(extra="forbid")
    asset_id: int = Field(..., gt=0, description="ID del activo")
    quantity: int = Field(..., gt=0, description="Cantidad recibida")
    supplier: str = Field(..., min_length=1, description="Nombre del proveedor")
    office: NexovaOffice = Field(..., description="Valencia o Miami")


class AssetMovementResponse(BaseModel):
    """Confirmación compacta de movimiento; omite FK y usuario interno."""
    id: int
    quantity: int
    asset_name: str


class AssetEntryResponse(AssetMovementResponse):
    pass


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
    pass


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
