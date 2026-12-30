from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class WeeklyLocationPerformanceItem(BaseModel):
    location_id: str
    country: str
    total_purchase_cost: float
    total_waste_cost: float
    waste_ratio: float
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


class PipelineRunTaskRequest(BaseModel):
    week_start: date | None = None


class TaskAcceptedResponse(BaseModel):
    task_id: str


class TaskStatusResponse(BaseModel):
    task_id: str
    status: Literal['pending', 'started', 'success', 'failure']
    result: dict | None = None
