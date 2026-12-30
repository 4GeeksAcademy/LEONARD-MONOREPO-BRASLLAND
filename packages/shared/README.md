# Shared Brasaland Incident Rules

`incidents.py` is the shared source for incident categories, lifecycle states,
origins, branch IDs, model-field validation, and the historical CSV rules and
status mapping. The analyzer and seed script reuse the CSV validator; the API
model and seeder reuse the incident-field validator.

`incident-options.json` holds the categories, statuses, origins, branches, labels and
allowed transitions of the incident manager briefing. `incidents.py` and the backoffice
both read it, so a value is changed in one place.

The historical CSV uses other codes. `CSV_CATEGORY_TO_INCIDENT`, `CSV_LOCATION_TO_BRANCH`
and `CSV_STATUS_TO_INCIDENT` translate them when seeding; imported records use `customer`
origin.
