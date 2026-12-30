"""Load the inventory records of the briefing. Running it again changes nothing."""

import argparse
import sys
from pathlib import Path

from sqlmodel import Session, SQLModel, select

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "packages")]

from services.api.app.database import engine  # noqa: E402
from services.api.app.models import Ingredient, IngredientEntry, IngredientExit  # noqa: E402
from services.api.auth import open_auth_database  # noqa: E402

INGREDIENTS = (
    ("Beef brisket", "BRS-BEEF-001", "kg", "meat", "CO"),
    ("Pork ribs", "BRS-PORK-001", "kg", "meat", "US"),
    ("Chimichurri sauce", "BRS-SAUCE-001", "litre", "sauce", "CO"),
    ("House BBQ sauce", "BRS-SAUCE-002", "litre", "sauce", "US"),
    ("Yuca (cassava)", "BRS-PROD-001", "kg", "produce", "CO"),
    ("Takeaway box (M)", "BRS-PKG-001", "unit", "packaging", "CO"),
)
ENTRIES = {
    "BRS-BEEF-001": [(50, "Carnes del Valle S.A.", 1), (30, "Carnes del Valle S.A.", 2)],
    "BRS-PORK-001": [(40, "MiamiMeat Co.", 11)],
    "BRS-SAUCE-001": [(25, "Salsas Artesanales Ltda.", 1)],
}
EXITS = {
    "BRS-BEEF-001": [(18, "consumption", 1, None), (2, "waste", 2, "expired")],
    "BRS-PORK-001": [(12, "consumption", 11, None)],
    "BRS-SAUCE-001": [(5, "consumption", 1, None)],
}


def seed_inventory(session: Session, user_uuid: str) -> int:
    """Insert the missing ingredients, each with its orders. Return how many were inserted."""
    inserted = 0
    for name, sku, unit, category, country in INGREDIENTS:
        if session.exec(select(Ingredient).where(Ingredient.sku == sku)).first():
            continue
        entries = [
            IngredientEntry(quantity=quantity, supplier_name=supplier, location_id=location, user_uuid=user_uuid)
            for quantity, supplier, location in ENTRIES.get(sku, [])
        ]
        exits = [
            IngredientExit(quantity=quantity, reason=reason, location_id=location, waste_reason=detail, user_uuid=user_uuid)
            for quantity, reason, location, detail in EXITS.get(sku, [])
        ]
        session.add(Ingredient(
            name=name, sku=sku, unit=unit, category=category, country=country, entries=entries, exits=exits,
        ))
        inserted += 1
    session.commit()
    return inserted


def find_user_uuid(email: str | None) -> str | None:
    with open_auth_database() as database:
        users = [user for user in database.table("users").all() if email is None or user["email"] == email.lower()]
    return users[0]["id"] if users else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", help="registered user who signs the orders; by default, the first one")
    arguments = parser.parse_args()
    if engine is None:
        print("Error: set SUPABASE_DATABASE_URL or the SUPABASE_DB_* variables in .env.", file=sys.stderr)
        return 1
    user_uuid = find_user_uuid(arguments.email)
    if user_uuid is None:
        print("Error: no registered user found. Create one in the application first.", file=sys.stderr)
        return 1
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        print(f"Inventory seeder: inserted {seed_inventory(session, user_uuid)} of {len(INGREDIENTS)} ingredients.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
