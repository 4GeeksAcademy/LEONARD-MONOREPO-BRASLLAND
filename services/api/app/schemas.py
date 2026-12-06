from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


IngredientCategory = Literal[
    "carne", "verduras_y_hortalizas", "salsas_y_condimentos", "bebidas",
    "packaging", "productos_limpieza", "lacteos", "carbon_y_combustible",
]
LocationId = Literal[
    "COL-01", "COL-02", "COL-03", "COL-04", "COL-05",
    "COL-06", "COL-07", "COL-08", "COL-09", "COL-10",
    "FLA-01", "FLA-02", "FLA-03", "FLA-04",
]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)]


class IngredientCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    sku: str = Field(min_length=1, max_length=64)
    category: IngredientCategory
    unit: str = Field(min_length=1, max_length=24)
    minimum_stock: Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)] = Decimal("10")


class IngredientRead(IngredientCreate):
    id: int
    current_stock: float
    daysUntilStockout: float | None = None


class IngredientEntryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ingredient_id: int = Field(gt=0)
    location_id: LocationId
    quantity: Quantity
    unit_price: Annotated[Decimal | None, Field(gt=0, max_digits=14, decimal_places=3)] = None
    supplier_id: str | None = Field(default=None, min_length=1, max_length=64)


class IngredientExitCreate(IngredientEntryCreate):
    unit_price: Annotated[Decimal | None, Field(gt=0, max_digits=14, decimal_places=3)] = None
    waste_reason: Literal["expired", "kitchen error", "theft"] | None = None

    @model_validator(mode="after")
    def require_price_for_waste(self):
        if self.waste_reason is not None and self.unit_price is None:
            raise ValueError("A unit price is required when an exit is classified as waste.")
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
    location_id: LocationId
    quantity: float
    unit_price: float | None = None
    created_at: datetime
    expected_unit_price: float | None = None
    supplier_id: str | None = None
    user_uuid: str


class IngredientExitRead(IngredientEntryRead):
    waste_reason: Literal["expired", "kitchen error", "theft"] | None = None


class IngredientOrderRead(BaseModel):
    id: int
    order_type: Literal["inbound", "outbound"]
    ingredient_id: int
    ingredient_name: str
    ingredient_sku: str
    location_id: LocationId
    quantity: float
    unit_price: float | None = None
    expected_unit_price: float | None = None
    supplier_id: str | None = None
    waste_reason: Literal["expired", "kitchen error", "theft"] | None = None
    created_at: datetime
    user_uuid: str