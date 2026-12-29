from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: str
    database: str


class FieldCorrectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    field_name: str
    original_value: str
    corrected_value: str
    created_at: datetime


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    receipt_id: uuid.UUID
    alert_type: str
    severity: str
    message: str
    is_resolved: bool
    created_at: datetime


class ReceiptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    merchant_name: str
    category: str
    currency: str
    total_amount: float
    receipt_date: date | None
    due_date: date | None
    is_paid: bool
    raw_ocr_text: str
    ocr_confidence: float
    status: str
    created_at: datetime
    updated_at: datetime
    corrections: list[FieldCorrectionOut]
    alerts: list[AlertOut]


class ReceiptUpdateRequest(BaseModel):
    merchant_name: str | None = None
    category: str | None = None
    total_amount: float | None = None
    receipt_date: date | None = None
    due_date: date | None = None
    is_paid: bool | None = None


class CategorySpendItem(BaseModel):
    category: str
    amount: float
    count: int


class ActiveAlertItem(BaseModel):
    id: uuid.UUID
    receipt_id: uuid.UUID
    merchant_name: str
    alert_type: str
    severity: str
    message: str
    due_date: date | None
    created_at: datetime


class SummaryMetricsResponse(BaseModel):
    total_receipts: int
    verified_receipts: int
    total_spend_php: float
    unpaid_bills_count: int
    unpaid_bills_total_php: float
    active_alerts_count: int
    avg_ocr_confidence: float
    ocr_accuracy_pct: float
    corrections_count: int
    category_breakdown: list[CategorySpendItem]
    active_alerts: list[ActiveAlertItem]
