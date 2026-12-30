import json
import re
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Mapping


# Shared with the backoffice, which reads the same file.
_OPTIONS = json.loads(Path(__file__).with_name("incident-options.json").read_text(encoding="utf-8"))
INCIDENT_CATEGORIES = tuple(_OPTIONS["categories"])
INCIDENT_STATUSES = tuple(_OPTIONS["statuses"])
INCIDENT_ORIGINS = tuple(_OPTIONS["origins"])
INCIDENT_BRANCHES = tuple(_OPTIONS["branches"])
INCIDENT_TRANSITIONS = {status: frozenset(allowed) for status, allowed in _OPTIONS["transitions"].items()}
INCIDENT_FIELD_MESSAGES = {
    "title": "Enter a title of 160 characters or fewer.",
    "description": "Enter a description of at least 5 characters.",
    "category": "Choose a valid incident category.",
    "status": "Choose a valid incident status.",
    "origin": "Choose a valid incident origin.",
    "branch": "Choose a valid branch.",
    "incident_id": "Use a positive whole number as the incident identifier.",
}

# The historical CSV has its own codes. Seeding translates them with these maps.
CSV_CATEGORY_TO_INCIDENT = {
    "CUSTOMER_COMPLAINT": "customer_complaint",
    "EQUIPMENT": "equipment_failure",
    "SUPPLY": "supply_issue",
    "FOOD_QUALITY": "customer_complaint",
    "STAFF": "staff_issue",
}
CSV_CATEGORIES = tuple(CSV_CATEGORY_TO_INCIDENT)
CSV_LOCATION_TO_BRANCH = {
    "COL-01": "medellin_centro",
    "COL-02": "medellin_laureles",
    "COL-03": "medellin_envigado",
    "COL-04": "medellin_bello",
    "COL-05": "medellin_itagui",
    "COL-06": "bogota_chapinero",
    "COL-07": "bogota_usaquen",
    "COL-08": "cali_granada",
    "COL-09": "barranquilla_norte",
    "COL-10": "central",
    "FLA-01": "miami_doral",
    "FLA-02": "miami_hialeah",
    "FLA-03": "miami_kendall",
    "FLA-04": "orlando_international",
}
CSV_STATUSES = ("OPEN", "CLOSED", "DISCARDED")
CSV_STATUS_TO_INCIDENT = {
    "OPEN": "open",
    "CLOSED": "resolved",
    "DISCARDED": "discarded",
}
CSV_FIELDS = (
    "incident_id", "date", "location_id", "category", "description", "status",
    "customer_id", "satisfaction_score", "reporter_id",
)
CSV_RULES = {
    "location": "Missing or invalid location_id",
    "category": "Invalid or missing category",
    "description": "Empty or too-short description",
    "reporter": "Missing or invalid reporter_id",
    "closed_score": "Closed case, no score",
    "score": "Invalid satisfaction_score (integer 1-5 required)",
    "incident_id": "Missing or invalid incident_id",
    "duplicate_id": "Duplicate incident_id",
    "date": "Missing or invalid date (YYYY-MM-DD required)",
    "status": "Missing or invalid status",
    "customer_id": "Invalid customer_id",
    "row_shape": "Incorrect number of CSV fields",
}


def _enum(name: str, values: tuple[str, ...]):
    return Enum(name, {value.upper(): value for value in values}, type=str)


IncidentCategory = _enum("IncidentCategory", INCIDENT_CATEGORIES)
IncidentStatus = _enum("IncidentStatus", INCIDENT_STATUSES)
IncidentOrigin = _enum("IncidentOrigin", INCIDENT_ORIGINS)
IncidentBranch = _enum("IncidentBranch", INCIDENT_BRANCHES)


def validate_incident_values(values: Mapping[str, object]) -> dict[str, str]:
    errors = {}
    for field in ("title", "description", "category", "status", "origin", "branch"):
        value = values.get(field)
        if value is None or not str(value).strip():
            errors[field] = INCIDENT_FIELD_MESSAGES[field]

    title = str(values.get("title") or "").strip()
    description = str(values.get("description") or "").strip()
    category = getattr(values.get("category"), "value", values.get("category"))
    status = getattr(values.get("status"), "value", values.get("status"))
    origin = getattr(values.get("origin"), "value", values.get("origin"))
    branch = getattr(values.get("branch"), "value", values.get("branch"))
    if title and len(title) > 160:
        errors["title"] = INCIDENT_FIELD_MESSAGES["title"]
    if description and len(description) < 5:
        errors["description"] = INCIDENT_FIELD_MESSAGES["description"]
    if category and category not in INCIDENT_CATEGORIES:
        errors["category"] = INCIDENT_FIELD_MESSAGES["category"]
    if status and status not in INCIDENT_STATUSES:
        errors["status"] = INCIDENT_FIELD_MESSAGES["status"]
    if origin and origin not in INCIDENT_ORIGINS:
        errors["origin"] = INCIDENT_FIELD_MESSAGES["origin"]
    if branch and branch not in INCIDENT_BRANCHES:
        errors["branch"] = INCIDENT_FIELD_MESSAGES["branch"]
    return errors


def validate_csv_record(values: Mapping[str, str], seen_ids: bytearray, row_shape: bool = False) -> set[str]:
    problems = set()
    if row_shape:
        problems.add("row_shape")
    if values["location_id"] not in CSV_LOCATION_TO_BRANCH:
        problems.add("location")
    if values["category"] not in CSV_CATEGORIES:
        problems.add("category")
    if len(values["description"]) < 5:
        problems.add("description")
    if not re.fullmatch(r"MGR-[0-9]{2}", values["reporter_id"]):
        problems.add("reporter")
    if not re.fullmatch(r"BRS-[0-9]{6}", values["incident_id"]):
        problems.add("incident_id")
    else:
        identifier = int(values["incident_id"][4:])
        if seen_ids[identifier]:
            problems.add("duplicate_id")
        seen_ids[identifier] = 1
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", values["date"]):
            raise ValueError
        date.fromisoformat(values["date"])
    except ValueError:
        problems.add("date")
    if values["status"] not in CSV_STATUSES:
        problems.add("status")
    if values["customer_id"] and not re.fullmatch(r"CLI-[0-9]{6}", values["customer_id"]):
        problems.add("customer_id")
    score = values["satisfaction_score"]
    if values["status"] == "CLOSED" and not score:
        problems.add("closed_score")
    if score and score not in ("1", "2", "3", "4", "5"):
        problems.add("score")
    return problems
