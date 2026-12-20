from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class WeeklyLocationPerformanceItem(BaseModel):
    location_id: str
    country: str
    total_purchase_cost: Decimal
    total_waste_cost: Decimal
    waste_ratio: Decimal
    stockout_events_count: int
    price_alert_events_count: int
    currency: str


class WeeklyLocationPerformanceResponse(BaseModel):
    week_start: date
    locations: list[WeeklyLocationPerformanceItem]


class PipelineRunLatestResponse(BaseModel):
    run_id: str
    started_at: datetime
    ended_at: datetime | None
    records_processed: int
    status: str
    captured_errors: str | None


class PipelineRunTriggerResponse(BaseModel):
    run_id: str
    week_start: date
    status: str
    captured_errors: str | None
    extracted_records: int
    rows_written: int
    optional_snapshot: str


class PipelineRunTaskRequest(BaseModel):
    week_start: date


class TaskAcceptedResponse(BaseModel):
    task_id: str


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    result: dict | None = None
