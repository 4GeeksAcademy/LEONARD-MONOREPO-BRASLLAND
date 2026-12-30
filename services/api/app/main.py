import io
import logging
import os
import sys
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packages"))

from incident_analysis import AnalysisError, RULES, analyze_csv, results_csv
from shared.incidents import INCIDENT_FIELD_MESSAGES
from services.api.auth import (
    CurrentUser, auth_router, configure_auth, open_auth_database, profiles_router,
    public_router, require_authentication, users_router,
)
from services.api.database import open_database
from services.api.routers.suppliers import router as suppliers_router
from services.api.routers.incidents import router as incidents_router
from services.api.routers.inventory import router as inventory_router
from services.api.routers.telemetry import report_router, router as telemetry_router
from services.reporting.endpoints import router as reporting_router, tasks_router
from services.api.app.database import engine
from services.api.app import models as inventory_models
from pydantic import BaseModel
from sqlmodel import SQLModel
from services.api.seed import seed_database


timing_logger = logging.getLogger("api.timing")
if not timing_logger.handlers:
    timing_handler = logging.StreamHandler()
    timing_handler.setFormatter(logging.Formatter("%(message)s"))
    timing_logger.addHandler(timing_handler)
    timing_logger.setLevel(logging.INFO)
    timing_logger.propagate = False
MAX_UPLOAD_BYTES = 256 * 1024 * 1024
SESSION_TTL = 3600
MAX_SESSIONS = 128
analyses = OrderedDict()
cache_lock = threading.Lock()


class UploadLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length", b"0")
        if content_length.isdigit() and int(content_length) > MAX_UPLOAD_BYTES:
            return await JSONResponse(
                status_code=413, content={"detail": "Upload exceeds the 256 MiB limit."}
            )(scope, receive, send)
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_UPLOAD_BYTES:
                raise HTTPException(413, "Upload exceeds the 256 MiB limit.")
            return message

        await self.app(scope, limited_receive, send)


@asynccontextmanager
async def lifespan(app):
    configure_auth(app)
    app.state.telemetry_endpoint = os.environ.get(
        "TELEMETRY_ENDPOINT", "http://localhost:8012/telemetry/events",
    )
    if engine is not None:
        SQLModel.metadata.create_all(engine)
    with open_database() as database, open_auth_database() as auth_database:
        seed_database(database)
        app.state.suppliers_db = database
        app.state.auth_db = auth_database
        yield


app = FastAPI(
    title="Brasaland Digital API", version="1.1.0", lifespan=lifespan,
    dependencies=[Depends(require_authentication)],
)
app.add_middleware(UploadLimitMiddleware)


@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = (time.perf_counter() - start) * 1000
    timing_logger.info("%s %s -> %s | %.1fms", request.method, request.url.path, response.status_code, duration)
    return response

app.include_router(public_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)
app.include_router(suppliers_router)
app.include_router(incidents_router)
app.include_router(inventory_router)
app.include_router(report_router)
app.include_router(reporting_router)
app.include_router(tasks_router)
telemetry_app = FastAPI(title="Brasaland Telemetry Receiver")
telemetry_app.include_router(telemetry_router)
app.mount("/telemetry", telemetry_app)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError):
    # The incident manager answers 400 with its own wording; the rest of the API keeps 422.
    is_incident = request.url.path.startswith("/api/incidents") and request.url.path != "/api/incidents/analyze"
    messages = INCIDENT_FIELD_MESSAGES if is_incident else {}
    fields = []
    for issue in error.errors():
        field = ".".join(str(part) for part in issue["loc"][1:]) or "request"
        message = issue["msg"] if issue["type"] == "extra_forbidden" else messages.get(field, issue["msg"])
        fields.append({"field": field, "message": message})
    return JSONResponse(status_code=400 if is_incident else 422, content={"detail": fields})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, error: Exception):
    return JSONResponse(status_code=500, content={"detail": "An unexpected error occurred."})


def expire_cache() -> None:
    now = time.monotonic()
    for token, (created, _) in list(analyses.items()):
        if now - created >= SESSION_TTL:
            del analyses[token]


class HealthRead(BaseModel):
    status: str


class SatisfactionRead(BaseModel):
    scored_cases: int
    closed_cases: int
    average: float | None
    scores: dict[str, int]


class AnalysisRead(BaseModel):
    total_records: int
    valid_records: int
    invalid_records: int
    invalid_breakdown: dict[str, int]
    categories: dict[str, int]
    statuses: dict[str, int]
    satisfaction: SatisfactionRead
    rule_labels: dict[str, str]


@app.get("/health", response_model=HealthRead)
def health():
    return {"status": "ok"}


@app.post("/api/incidents/analyze", response_model=AnalysisRead)
def analyze_incidents(current: CurrentUser, response: Response, file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(415, "Select a .csv file encoded as UTF-8.")
    source = io.TextIOWrapper(file.file, encoding="utf-8-sig", newline="")
    try:
        summary = analyze_csv(source)
    except AnalysisError as error:
        raise HTTPException(400, str(error)) from error
    finally:
        source.detach()
    with cache_lock:
        expire_cache()
        analyses[current.id] = (time.monotonic(), summary)
        analyses.move_to_end(current.id)
        while len(analyses) > MAX_SESSIONS:
            analyses.popitem(last=False)
    response.headers["Cache-Control"] = "no-store"
    return {**summary, "rule_labels": RULES}


@app.get(
    "/api/incidents/results/export", response_model=None,
    response_class=Response, responses={200: {"content": {"text/csv": {}}}},
)
def export_results(current: CurrentUser):
    with cache_lock:
        expire_cache()
        cached = analyses.get(current.id)
    if cached is None:
        raise HTTPException(404, "No analysis is available for this user. Upload a CSV first; results expire after one hour.")
    return Response(
        content=results_csv(cached[1]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="results.csv"', "Cache-Control": "no-store"},
    )


@app.get("/", response_model=None, include_in_schema=False)
def home():
    return RedirectResponse("/backoffice/")


frontend = ROOT / "uis" / "backoffice" / "public"
if frontend.exists():
    app.mount("/backoffice", StaticFiles(directory=frontend, html=True), name="backoffice")
