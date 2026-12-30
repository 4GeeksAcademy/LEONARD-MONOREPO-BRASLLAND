from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, Column, Numeric
from sqlmodel import Field, Relationship, SQLModel


LOCATION_CHECK = "location_id BETWEEN 1 AND 14"


class Ingredient(SQLModel, table=True):
    __tablename__ = "ingredients"
    __table_args__ = (CheckConstraint("country IN ('CO', 'US')", name="ck_ingredients_country"),)

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, index=True)
    sku: str = Field(max_length=64, unique=True, index=True)
    category: str = Field(max_length=40)
    unit: str = Field(max_length=24)
    country: str = Field(max_length=2, index=True)
    minimum_stock: Decimal = Field(default=Decimal("10"), sa_column=Column(Numeric(14, 3), nullable=False, server_default="10"))

    entries: list["IngredientEntry"] = Relationship(back_populates="ingredient")
    exits: list["IngredientExit"] = Relationship(back_populates="ingredient")


class IngredientEntry(SQLModel, table=True):
    __tablename__ = "ingredient_entries"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_ingredient_entries_positive_quantity"),
        CheckConstraint(LOCATION_CHECK, name="ck_ingredient_entries_location"),
    )

    id: int | None = Field(default=None, primary_key=True)
    ingredient_id: int = Field(foreign_key="ingredients.id", index=True, ondelete="RESTRICT")
    location_id: int = Field(index=True)
    quantity: Decimal = Field(sa_column=Column(Numeric(14, 3), nullable=False))
    unit_price: Decimal | None = Field(default=None, sa_column=Column(Numeric(14, 3), nullable=True))
    supplier_name: str = Field(max_length=120)
    supplier_id: str | None = Field(default=None, max_length=64)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    user_uuid: str = Field(max_length=36, index=True)

    ingredient: Ingredient = Relationship(back_populates="entries")


class IngredientExit(SQLModel, table=True):
    __tablename__ = "ingredient_exits"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_ingredient_exits_positive_quantity"),
        CheckConstraint(LOCATION_CHECK, name="ck_ingredient_exits_location"),
        CheckConstraint("reason IN ('consumption', 'waste')", name="ck_ingredient_exits_reason"),
    )

    id: int | None = Field(default=None, primary_key=True)
    ingredient_id: int = Field(foreign_key="ingredients.id", index=True, ondelete="RESTRICT")
    location_id: int = Field(index=True)
    quantity: Decimal = Field(sa_column=Column(Numeric(14, 3), nullable=False))
    unit_price: Decimal | None = Field(default=None, sa_column=Column(Numeric(14, 3), nullable=True))
    reason: str = Field(max_length=16)
    waste_reason: str | None = Field(default=None, max_length=32)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), index=True)
    user_uuid: str = Field(max_length=36, index=True)

    ingredient: Ingredient = Relationship(back_populates="exits")
