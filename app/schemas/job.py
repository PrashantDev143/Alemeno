import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.job import JobStatus
from app.models.summary import RiskLevel


class JobCreatedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: uuid.UUID
    status: JobStatus
    filename: str
    created_at: datetime


class SummaryBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_spend_inr: Decimal
    total_spend_usd: Decimal
    anomaly_count: int
    risk_level: RiskLevel


class SummaryFull(SummaryBrief):
    id: uuid.UUID
    job_id: uuid.UUID
    top_merchants: list[dict[str, Any]]
    narrative: str


class JobStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: uuid.UUID
    status: JobStatus
    filename: str
    row_count_raw: int
    row_count_clean: int | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
    summary: SummaryBrief | None = None


class JobListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: uuid.UUID
    filename: str
    status: JobStatus
    row_count_raw: int
    created_at: datetime


class JobListResponse(BaseModel):
    total: int
    page: int
    limit: int
    items: list[JobListItem]
