from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from services.api.app.database import get_db
from services.api.app.models import Ingredient, IngredientEntry, IngredientExit
from services.api.app.schemas import (
    Country, DirectStockEditCreate, DirectStockEditRead, IngredientCreate, IngredientEntryCreate,
    IngredientEntryRead, IngredientExitCreate, IngredientExitRead, IngredientOrderRead,
    IngredientRead, LocationId,
)
from services.api.auth import CurrentUser
from services.api.cache import TTLCache


router = APIRouter(prefix="/inventory", tags=["Inventory"])
# Shared by all users: it holds no personal data. Every write below clears it.
products_cache = TTLCache(ttl=15, max_entries=64)
DatabaseSession = Annotated[Session, Depends(get_db)]
IngredientId = Annotated[int, Path(gt=0)]


def stock_totals(session: Session, location_id: int | None = None) -> dict[int, Decimal]:
    """Net stock per ingredient: for the whole chain, or for one location when it is given."""
    totals: dict[int, Decimal] = {}
    for order, sign in ((IngredientEntry, 1), (IngredientExit, -1)):
        query = select(order.ingredient_id, func.sum(order.quantity)).group_by(order.ingredient_id)
        if location_id is not None:
            query = query.where(order.location_id == location_id)
        for ingredient_id, quantity in session.exec(query).all():
            totals[ingredient_id] = totals.get(ingredient_id, Decimal(0)) + sign * quantity
    return totals


def as_text(quantity: Decimal) -> str:
    return f"{quantity.normalize():f}"


def as_float(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def ingredient_response(ingredient: Ingredient, current_stock: Decimal) -> IngredientRead:
    return IngredientRead(
        id=ingredient.id,
        name=ingredient.name,
        sku=ingredient.sku,
        category=ingredient.category,
        unit=ingredient.unit,
        country=ingredient.country,
        minimum_stock=float(ingredient.minimum_stock),
        current_stock=float(current_stock),
    )


def ingredient_or_404(session: Session, ingredient_id: int, *, lock: bool = False) -> Ingredient:
    query = select(Ingredient).where(Ingredient.id == ingredient_id)
    if lock:
        query = query.with_for_update()
    ingredient = session.exec(query).first()
    if ingredient is None:
        raise HTTPException(404, "Ingredient not found.")
    return ingredient


def order_response(order: IngredientEntry | IngredientExit) -> IngredientOrderRead:
    inbound = isinstance(order, IngredientEntry)
    details = (
        {"supplier_name": order.supplier_name, "supplier_id": order.supplier_id} if inbound
        else {"reason": order.reason, "waste_reason": order.waste_reason}
    )
    return IngredientOrderRead(
        id=order.id,
        order_type="inbound" if inbound else "outbound",
        ingredient_id=order.ingredient_id,
        ingredient_name=order.ingredient.name,
        ingredient_sku=order.ingredient.sku,
        ingredient_unit=order.ingredient.unit,
        country=order.ingredient.country,
        quantity=float(order.quantity),
        location_id=order.location_id,
        created_at=order.created_at,
        user_uuid=order.user_uuid,
        unit_price=as_float(order.unit_price),
        **details,
    )


@router.get("/products", response_model=list[IngredientRead])
def list_ingredients(
    session: DatabaseSession, country: Country | None = None, location_id: LocationId | None = None,
):
    def build() -> list[IngredientRead]:
        totals = stock_totals(session, location_id)
        query = select(Ingredient).order_by(Ingredient.name, Ingredient.id)
        if country is not None:
            query = query.where(Ingredient.country == country)
        ingredients = session.exec(query).all()
        return [ingredient_response(item, totals.get(item.id, Decimal(0))) for item in ingredients]

    return products_cache.get_or_set(f"{country}:{location_id}", build)


@router.post("/products", response_model=IngredientRead, status_code=201)
def create_ingredient(payload: IngredientCreate, session: DatabaseSession, current_user: CurrentUser):
    ingredient = Ingredient(**payload.model_dump())
    session.add(ingredient)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, "An ingredient with this SKU already exists.") from error
    products_cache.clear()
    session.refresh(ingredient)
    return ingredient_response(ingredient, Decimal(0))


@router.patch("/products/{ingredient_id}/direct-edit", response_model=DirectStockEditRead)
def reject_direct_stock_edit(
    ingredient_id: IngredientId,
    payload: DirectStockEditCreate,
    session: DatabaseSession,
    current_user: CurrentUser,
):
    ingredient_or_404(session, ingredient_id)
    raise HTTPException(
        status_code=403,
        detail="Direct stock edits require an inbound or outbound order reference.",
    )


@router.get("/products/{ingredient_id}", response_model=IngredientRead)
def get_ingredient(
    ingredient_id: IngredientId, session: DatabaseSession, location_id: LocationId | None = None,
):
    ingredient = ingredient_or_404(session, ingredient_id)
    current_stock = stock_totals(session, location_id).get(ingredient_id, Decimal(0))
    period_start = datetime.now(timezone.utc) - timedelta(days=30)
    usage_query = (
        select(func.sum(IngredientExit.quantity))
        .where(IngredientExit.ingredient_id == ingredient_id)
        .where(IngredientExit.created_at >= period_start)
    )
    if location_id is not None:
        usage_query = usage_query.where(IngredientExit.location_id == location_id)
    recent_usage = session.exec(usage_query).one()
    daily_usage = (recent_usage or Decimal(0)) / Decimal(30)
    days_until_stockout = float(current_stock / daily_usage) if daily_usage > 0 else None
    response = ingredient_response(ingredient, current_stock)
    response.daysUntilStockout = days_until_stockout
    return response


@router.post("/orders/inbound", response_model=IngredientEntryRead, status_code=201)
def create_inbound_order(
    payload: IngredientEntryCreate, session: DatabaseSession, current_user: CurrentUser,
):
    ingredient_or_404(session, payload.ingredient_id)
    prior_price = session.exec(
        select(IngredientEntry.unit_price)
        .where(IngredientEntry.ingredient_id == payload.ingredient_id)
        .where(IngredientEntry.supplier_name == payload.supplier_name)
        # Locations 1 to 10 pay in COP and 11 to 14 in USD, so prices are only compared within a country.
        .where(IngredientEntry.location_id <= 10 if payload.location_id <= 10 else IngredientEntry.location_id > 10)
        .where(IngredientEntry.unit_price.is_not(None))
        .order_by(IngredientEntry.created_at.desc(), IngredientEntry.id.desc())
        .limit(1)
    ).first()
    order = IngredientEntry(
        **payload.model_dump(),
        created_at=datetime.now(timezone.utc),
        user_uuid=current_user.id,
    )
    session.add(order)
    session.commit()
    products_cache.clear()
    session.refresh(order)
    return IngredientEntryRead(
        id=order.id,
        ingredient_id=order.ingredient_id,
        quantity=float(order.quantity),
        supplier_name=order.supplier_name,
        location_id=order.location_id,
        unit_price=as_float(order.unit_price),
        expected_unit_price=as_float(prior_price),
        supplier_id=order.supplier_id,
        created_at=order.created_at,
        user_uuid=order.user_uuid,
    )


@router.post("/orders/outbound", response_model=IngredientExitRead, status_code=201)
def create_outbound_order(
    payload: IngredientExitCreate, session: DatabaseSession, current_user: CurrentUser,
):
    # The lock keeps two simultaneous exits from both passing the check below.
    ingredient = ingredient_or_404(session, payload.ingredient_id, lock=True)
    available = stock_totals(session).get(payload.ingredient_id, Decimal(0))
    if payload.quantity > available:
        raise HTTPException(
            400,
            f"Insufficient stock for ingredient '{ingredient.name}'. "
            f"Available: {as_text(available)}, requested: {as_text(payload.quantity)}.",
        )
    order = IngredientExit(
        **payload.model_dump(),
        created_at=datetime.now(timezone.utc),
        user_uuid=current_user.id,
    )
    session.add(order)
    session.commit()
    products_cache.clear()
    session.refresh(order)
    return IngredientExitRead(
        id=order.id,
        ingredient_id=order.ingredient_id,
        quantity=float(order.quantity),
        reason=order.reason,
        location_id=order.location_id,
        unit_price=as_float(order.unit_price),
        waste_reason=order.waste_reason,
        created_at=order.created_at,
        user_uuid=order.user_uuid,
    )


@router.get("/orders", response_model=list[IngredientOrderRead])
def list_orders(session: DatabaseSession, location_id: LocationId | None = None):
    inbound_query = select(IngredientEntry).options(selectinload(IngredientEntry.ingredient))
    outbound_query = select(IngredientExit).options(selectinload(IngredientExit.ingredient))
    if location_id is not None:
        inbound_query = inbound_query.where(IngredientEntry.location_id == location_id)
        outbound_query = outbound_query.where(IngredientExit.location_id == location_id)
    orders = [order_response(order) for query in (inbound_query, outbound_query) for order in session.exec(query).all()]
    return sorted(orders, key=lambda order: (order.created_at, order.id), reverse=True)
