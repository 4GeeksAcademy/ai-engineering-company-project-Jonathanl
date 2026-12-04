"""Router para gestión de inventario - endpoints bajo /inventory."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlmodel import select, func

from services.api.database import get_db_session
from services.api.cache import TTLCache
from services.api.models import Asset, AssetEntry, AssetExit
from services.api.schemas_inventory import (
    AssetRequest, AssetResponse,
    AssetEntryRequest, AssetEntryResponse,
    AssetExitRequest, AssetExitResponse,
    OrderResponse,
)
from services.api.security import get_current_user
from services.api.user_models import User


router = APIRouter(prefix="/inventory", tags=["inventory"])

# Responses are scoped to the authenticated principal; keep TTL short because
# inventory stock and movement history can change during normal operations.
_PRODUCTS_TTL_SECONDS = 30
_ORDERS_TTL_SECONDS = 15
_products_cache: TTLCache[list[dict]] = TTLCache(_PRODUCTS_TTL_SECONDS)
_orders_cache: TTLCache[list[dict]] = TTLCache(_ORDERS_TTL_SECONDS)


def invalidate_inventory_cache() -> None:
    """Clear inventory read models after any successful inventory write."""
    _products_cache.invalidate()
    _orders_cache.invalidate()


def _cache_key(session: Session, user_id: UUID, resource: str = "all") -> str:
    # Engine identity also separates isolated app/test databases in one process.
    return f"{id(session.get_bind())}:{user_id}:{resource}"


# ============================================================================
# Funciones auxiliares
# ============================================================================

def calculate_current_stock(session: Session, asset_id: int) -> int:
    """Calcula el stock actual de un activo como SUM(entries) - SUM(exits)."""
    # Suma de entradas
    entries_sum = session.exec(
        select(func.sum(AssetEntry.quantity)).where(AssetEntry.asset_id == asset_id)
    ).first() or 0
    
    # Suma de salidas
    exits_sum = session.exec(
        select(func.sum(AssetExit.quantity)).where(AssetExit.asset_id == asset_id)
    ).first() or 0
    
    return entries_sum - exits_sum


def asset_to_response(session: Session, asset: Asset) -> AssetResponse:
    """Convierte un modelo Asset a AssetResponse con stock calculado."""
    current_stock = calculate_current_stock(session, asset.id)
    return AssetResponse(
        id=asset.id,
        name=asset.name,
        sku=asset.sku,
        category=asset.category,
        office=asset.office,
        current_stock=current_stock,
    )


# ============================================================================
# GET /inventory/products
# ============================================================================

@router.get("/products", response_model=list[AssetResponse])
def list_assets(
    session: Session = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Lista todos los activos con stock actual calculado."""
    cache_key = _cache_key(session, current_user.id, "products")
    cached = _products_cache.get(cache_key)
    if cached is not None:
        return cached
    assets = session.exec(select(Asset)).all()
    response = [asset_to_response(session, asset) for asset in assets]
    _products_cache.set(cache_key, response)
    return response


# ============================================================================
# POST /inventory/products
# ============================================================================

@router.post("/products", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
def create_asset(
    asset_request: AssetRequest,
    session: Session = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Registra un nuevo activo."""
    # Verificar que el SKU no exista
    existing = session.exec(select(Asset).where(Asset.sku == asset_request.sku)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El SKU '{asset_request.sku}' ya existe."
        )
    
    asset = Asset(**asset_request.dict())
    session.add(asset)
    session.commit()
    session.refresh(asset)
    invalidate_inventory_cache()
    
    return asset_to_response(session, asset)


# ============================================================================
# GET /inventory/products/{id}
# ============================================================================

@router.get("/products/{asset_id}", response_model=AssetResponse)
def get_asset(
    asset_id: int,
    session: Session = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Obtiene un activo específico con su stock actual."""
    cache_key = _cache_key(session, current_user.id, f"product:{asset_id}")
    cached = _products_cache.get(cache_key)
    if cached is not None:
        return cached
    asset = session.exec(select(Asset).where(Asset.id == asset_id)).first()
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Activo con ID {asset_id} no encontrado."
        )
    
    return asset_to_response(session, asset)


# ============================================================================
# POST /inventory/orders/inbound
# ============================================================================

@router.post("/orders/inbound", response_model=AssetEntryResponse, status_code=status.HTTP_201_CREATED)
def create_asset_entry(
    entry_request: AssetEntryRequest,
    session: Session = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Registra una entrada de activos (compra/entrega)."""
    # Verificar que el activo existe
    asset = session.exec(select(Asset).where(Asset.id == entry_request.asset_id)).first()
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Activo con ID {entry_request.asset_id} no encontrado."
        )
    
    # Crear la entrada
    entry = AssetEntry(
        **entry_request.model_dump(),
        user_uuid=str(current_user.id),
        created_at=datetime.now(timezone.utc),
    )
    session.add(entry)
    session.commit()
    session.refresh(entry)
    invalidate_inventory_cache()
    
    # Cargar la relación del activo
    session.refresh(entry, ["asset"])
    
    return AssetEntryResponse(id=entry.id, quantity=entry.quantity, asset_name=asset.name)


# ============================================================================
# POST /inventory/orders/outbound
# ============================================================================

@router.post("/orders/outbound", response_model=AssetExitResponse, status_code=status.HTTP_201_CREATED)
def create_asset_exit(
    exit_request: AssetExitRequest,
    session: Session = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Registra una salida de activos (asignación/consumo)."""
    # Verificar que el activo existe
    asset = session.exec(select(Asset).where(Asset.id == exit_request.asset_id)).first()
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Activo con ID {exit_request.asset_id} no encontrado."
        )
    
    # Verificar que hay suficiente stock
    current_stock = calculate_current_stock(session, exit_request.asset_id)
    if exit_request.quantity > current_stock:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient stock for asset '{asset.name}'. Available: {current_stock}, requested: {exit_request.quantity}."
        )
    
    # Crear la salida
    exit_record = AssetExit(
        **exit_request.model_dump(),
        user_uuid=str(current_user.id),
        created_at=datetime.now(timezone.utc),
    )
    session.add(exit_record)
    session.commit()
    session.refresh(exit_record)
    invalidate_inventory_cache()
    
    # Cargar la relación del activo
    session.refresh(exit_record, ["asset"])
    
    return AssetExitResponse(id=exit_record.id, quantity=exit_record.quantity, asset_name=asset.name)


# ============================================================================
# GET /inventory/orders
# ============================================================================

@router.get("/orders", response_model=list[OrderResponse])
def list_orders(
    session: Session = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Lista todas las órdenes (entradas y salidas)."""
    cache_key = _cache_key(session, current_user.id, "orders")
    cached = _orders_cache.get(cache_key)
    if cached is not None:
        return cached
    # Obtener todas las entradas
    entries = session.exec(select(AssetEntry)).all()
    entries_response = []
    for entry in entries:
        asset = session.exec(select(Asset).where(Asset.id == entry.asset_id)).first()
        entries_response.append({
            "id": entry.id,
            "type": "entry",
            "quantity": entry.quantity,
            "office": entry.office,
            "created_at": entry.created_at,
            "asset": {"name": asset.name, "sku": asset.sku},
            "supplier": entry.supplier,
        })
    
    # Obtener todas las salidas
    exits = session.exec(select(AssetExit)).all()
    exits_response = []
    for exit_record in exits:
        asset = session.exec(select(Asset).where(Asset.id == exit_record.asset_id)).first()
        exits_response.append({
            "id": exit_record.id,
            "type": "exit",
            "quantity": exit_record.quantity,
            "office": exit_record.office,
            "created_at": exit_record.created_at,
            "asset": {"name": asset.name, "sku": asset.sku},
            "exit_type": exit_record.exit_type,
            "assigned_to": exit_record.assigned_to,
        })
    
    # Combinar y ordenar por created_at descendente
    all_orders = entries_response + exits_response
    all_orders.sort(key=lambda x: x["created_at"], reverse=True)
    
    _orders_cache.set(cache_key, all_orders)
    return all_orders
