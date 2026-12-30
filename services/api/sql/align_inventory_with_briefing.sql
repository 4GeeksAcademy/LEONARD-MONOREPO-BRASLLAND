-- Brings inventory tables created before the briefing contract up to date, keeping their data.
-- Run it once, after add_inventory_telemetry_columns.sql, with the API stopped. New databases do not need it.
BEGIN;

ALTER TABLE ingredient_entries DROP CONSTRAINT IF EXISTS ck_ingredient_entries_location;
ALTER TABLE ingredient_exits DROP CONSTRAINT IF EXISTS ck_ingredient_exits_location;

-- An ingredient received only in Florida belongs to the US market; the rest, to Colombia.
ALTER TABLE ingredients ADD COLUMN country VARCHAR(2);
UPDATE ingredients AS ingredient SET country = CASE
    WHEN EXISTS (SELECT 1 FROM ingredient_entries WHERE ingredient_id = ingredient.id AND location_id LIKE 'FLA-%')
     AND NOT EXISTS (SELECT 1 FROM ingredient_entries WHERE ingredient_id = ingredient.id AND location_id LIKE 'COL-%')
    THEN 'US' ELSE 'CO' END;
ALTER TABLE ingredients ALTER COLUMN country SET NOT NULL;
ALTER TABLE ingredients ADD CONSTRAINT ck_ingredients_country CHECK (country IN ('CO', 'US'));
CREATE INDEX ix_ingredients_country ON ingredients (country);

-- The briefing has no category for dairy or charcoal: the nearest ones are used.
UPDATE ingredients SET category = CASE category
    WHEN 'carne' THEN 'meat'
    WHEN 'verduras_y_hortalizas' THEN 'produce'
    WHEN 'lacteos' THEN 'produce'
    WHEN 'salsas_y_condimentos' THEN 'sauce'
    WHEN 'bebidas' THEN 'beverage'
    WHEN 'productos_limpieza' THEN 'cleaning'
    WHEN 'carbon_y_combustible' THEN 'cleaning'
    ELSE category END;
UPDATE ingredients SET unit = CASE
    WHEN lower(unit) IN ('l', 'lt', 'liter', 'liters', 'litres') THEN 'litre'
    WHEN lower(unit) IN ('kg', 'kgs', 'kilogram', 'kilograms') THEN 'kg'
    WHEN unit = 'litre' THEN 'litre'
    ELSE 'unit' END;

-- COL-01..COL-10 become 1..10 and FLA-01..FLA-04 become 11..14.
ALTER TABLE ingredient_entries ALTER COLUMN location_id TYPE INTEGER
    USING right(location_id, 2)::integer + CASE WHEN location_id LIKE 'FLA-%' THEN 10 ELSE 0 END;
ALTER TABLE ingredient_exits ALTER COLUMN location_id TYPE INTEGER
    USING right(location_id, 2)::integer + CASE WHEN location_id LIKE 'FLA-%' THEN 10 ELSE 0 END;
ALTER TABLE ingredient_entries ADD CONSTRAINT ck_ingredient_entries_location CHECK (location_id BETWEEN 1 AND 14);
ALTER TABLE ingredient_exits ADD CONSTRAINT ck_ingredient_exits_location CHECK (location_id BETWEEN 1 AND 14);

ALTER TABLE ingredient_entries ADD COLUMN supplier_name VARCHAR(120);
UPDATE ingredient_entries SET supplier_name = 'Not recorded';
ALTER TABLE ingredient_entries ALTER COLUMN supplier_name SET NOT NULL;

ALTER TABLE ingredient_exits ADD COLUMN reason VARCHAR(16);
UPDATE ingredient_exits SET reason = CASE WHEN waste_reason IS NULL THEN 'consumption' ELSE 'waste' END;
UPDATE ingredient_exits SET waste_reason = CASE waste_reason
    WHEN 'kitchen error' THEN 'kitchen_error' WHEN 'theft' THEN 'theft_suspected' ELSE waste_reason END;
ALTER TABLE ingredient_exits ALTER COLUMN reason SET NOT NULL;
ALTER TABLE ingredient_exits ADD CONSTRAINT ck_ingredient_exits_reason CHECK (reason IN ('consumption', 'waste'));

COMMIT;
