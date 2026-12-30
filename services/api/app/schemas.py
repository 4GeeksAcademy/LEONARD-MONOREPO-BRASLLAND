from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


IngredientCategory = Literal["meat", "produce", "sauce", "beverage", "packaging", "cleaning"]
Country = Literal["CO", "US"]
ExitReason = Literal["consumption", "waste"]
WasteReason = Literal["expired", "kitchen_error", "theft_suspected"]
# Locations 1 to 14 are managed outside this database, so they are not a foreign key.
LocationId = Annotated[int, Field(ge=1, le=14)]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)]


class IngredientCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    sku: str = Field(min_length=1, max_length=64)
    category: IngredientCategory
    unit: Literal["kg", "litre", "unit"]
    country: Country
    minimum_stock: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)] = Decimal("10")


class IngredientRead(BaseModel):
    id: int
    name: str
    sku: str
    category: IngredientCategory
    unit: str
    country: Country
    minimum_stock: float
    current_stock: float
    daysUntilStockout: float | None = None


class IngredientEntryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    ingredient_id: int = Field(gt=0)
    quantity: Quantity
    supplier_name: str = Field(min_length=1, max_length=120)
    location_id: LocationId
    unit_price: Quantity | None = None
    supplier_id: str | None = Field(default=None, min_length=1, max_length=64)


class IngredientExitCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ingredient_id: int = Field(gt=0)
    quantity: Quantity
    reason: ExitReason
    location_id: LocationId
    unit_price: Quantity | None = None
    waste_reason: WasteReason | None = None

    @model_validator(mode="after")
    def waste_reason_needs_waste(self):
        if self.waste_reason is not None and self.reason != "waste":
            raise ValueError("waste_reason is only accepted when reason is waste.")
        return self


class DirectStockEditCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location_id: LocationId
    attempted_quantity_change: int


class DirectStockEditRead(BaseModel):
    rejected: bool = True
    rejection_reason: Literal["no_order_reference"] = "no_order_reference"


class IngredientEntryRead(BaseModel):
    id: int
    ingredient_id: int
    quantity: float
    supplier_name: str
    location_id: int
    created_at: datetime
    user_uuid: str
    unit_price: float | None = None
    expected_unit_price: float | None = None
    supplier_id: str | None = None


class IngredientExitRead(BaseModel):
    id: int
    ingredient_id: int
    quantity: float
    reason: ExitReason
    location_id: int
    created_at: datetime
    user_uuid: str
    unit_price: float | None = None
    waste_reason: WasteReason | None = None


class IngredientOrderRead(BaseModel):
    id: int
    order_type: Literal["inbound", "outbound"]
    ingredient_id: int
    ingredient_name: str
    ingredient_sku: str
    ingredient_unit: str
    country: Country
    quantity: float
    location_id: int
    created_at: datetime
    user_uuid: str
    supplier_name: str | None = None
    supplier_id: str | None = None
    reason: ExitReason | None = None
    waste_reason: WasteReason | None = None
    unit_price: float | None = None
