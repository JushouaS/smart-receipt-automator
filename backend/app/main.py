from __future__ import annotations

import os
import shutil
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session, selectinload

from app.db import engine, get_db
from app.models import Alert, Base, FieldCorrection, Receipt
from app.ocr import evaluate_alerts, run_local_ocr
from app.schemas import (
    ActiveAlertItem,
    AlertOut,
    CategorySpendItem,
    HealthResponse,
    ReceiptOut,
    ReceiptUpdateRequest,
    SummaryMetricsResponse,
)

TRACKED_FIELDS = ("merchant_name", "category", "total_amount", "receipt_date", "due_date")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Smart Receipt Automator API",
    version="1.0.0",
    description="Local Tesseract OCR receipt/bill scanner with automated categorization, due-date alerts, and human-in-the-loop correction tracking.",
    lifespan=lifespan,
)

cors_origins_env = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
cors_origins = [o.strip() for o in cors_origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_upload_dir() -> Path:
    path = Path(os.getenv("UPLOAD_DIR", "/app/uploads"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_receipt_or_404(db: Session, receipt_id: uuid.UUID) -> Receipt:
    receipt = db.scalar(
        select(Receipt)
        .options(selectinload(Receipt.alerts), selectinload(Receipt.corrections))
        .where(Receipt.id == receipt_id)
    )
    if receipt is None:
        raise HTTPException(status_code=404, detail="Receipt not found")
    return receipt


@app.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unreachable: {exc}") from exc
    return HealthResponse(status="ok", database="connected")


@app.post("/api/receipts/upload", response_model=ReceiptOut, status_code=201)
async def upload_receipt(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ReceiptOut:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    ext = Path(file.filename).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
        raise HTTPException(status_code=400, detail="Unsupported image format")

    upload_dir = _get_upload_dir()
    stored_name = f"{uuid.uuid4().hex}_{Path(file.filename).name}"
    dest = upload_dir / stored_name

    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    try:
        extracted = run_local_ocr(dest)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {exc}") from exc

    receipt = Receipt(
        filename=Path(file.filename).name,
        file_path=str(dest),
        merchant_name=extracted.merchant_name,
        category=extracted.category,
        currency="PHP",
        total_amount=extracted.total_amount,
        receipt_date=extracted.receipt_date,
        due_date=extracted.due_date,
        is_paid=extracted.is_paid,
        raw_ocr_text=extracted.raw_ocr_text,
        ocr_confidence=extracted.ocr_confidence,
        status="needs_review" if extracted.ocr_confidence < 75.0 else "processed",
    )
    db.add(receipt)
    db.flush()

    for alert_spec in evaluate_alerts(
        merchant_name=receipt.merchant_name,
        total_amount=receipt.total_amount,
        due_date=receipt.due_date,
        is_paid=receipt.is_paid,
        ocr_confidence=receipt.ocr_confidence,
    ):
        db.add(
            Alert(
                receipt_id=receipt.id,
                alert_type=alert_spec["alert_type"],
                severity=alert_spec["severity"],
                message=alert_spec["message"],
            )
        )

    db.commit()
    return ReceiptOut.model_validate(_load_receipt_or_404(db, receipt.id))


@app.get("/api/receipts", response_model=list[ReceiptOut])
def list_receipts(db: Session = Depends(get_db)) -> list[ReceiptOut]:
    rows = (
        db.scalars(
            select(Receipt)
            .options(selectinload(Receipt.alerts), selectinload(Receipt.corrections))
            .order_by(desc(Receipt.created_at))
        )
        .all()
    )
    return [ReceiptOut.model_validate(r) for r in rows]


@app.patch("/api/receipts/{receipt_id}", response_model=ReceiptOut)
def update_receipt(
    receipt_id: uuid.UUID,
    payload: ReceiptUpdateRequest,
    db: Session = Depends(get_db),
) -> ReceiptOut:
    receipt = _load_receipt_or_404(db, receipt_id)
    updates = payload.model_dump(exclude_unset=True)

    for field_name, new_val in updates.items():
        old_val = getattr(receipt, field_name)
        if field_name in TRACKED_FIELDS and old_val != new_val:
            db.add(
                FieldCorrection(
                    receipt_id=receipt.id,
                    field_name=field_name,
                    original_value=str(old_val),
                    corrected_value=str(new_val),
                )
            )
        setattr(receipt, field_name, new_val)

    receipt.status = "verified"

    # Resolve overdue/due_soon alerts automatically if marked paid
    if receipt.is_paid:
        for alert in receipt.alerts:
            if alert.alert_type in ("overdue", "due_soon"):
                alert.is_resolved = True

    db.commit()
    return ReceiptOut.model_validate(_load_receipt_or_404(db, receipt.id))


@app.post("/api/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(alert_id: uuid.UUID, db: Session = Depends(get_db)) -> AlertOut:
    alert = db.scalar(select(Alert).where(Alert.id == alert_id))
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.is_resolved = True
    db.commit()
    db.refresh(alert)
    return AlertOut.model_validate(alert)


@app.get("/api/metrics/summary", response_model=SummaryMetricsResponse)
def get_summary(db: Session = Depends(get_db)) -> SummaryMetricsResponse:
    receipts = (
        db.scalars(
            select(Receipt)
            .options(selectinload(Receipt.alerts), selectinload(Receipt.corrections))
            .order_by(desc(Receipt.created_at))
        )
        .all()
    )

    total_receipts = len(receipts)
    verified_receipts = sum(1 for r in receipts if r.status == "verified")
    total_spend = round(sum(r.total_amount for r in receipts), 2)
    unpaid_bills = [r for r in receipts if not r.is_paid and r.due_date is not None]
    unpaid_total = round(sum(r.total_amount for r in unpaid_bills), 2)

    avg_conf = (
        round(sum(r.ocr_confidence for r in receipts) / total_receipts, 1)
        if total_receipts
        else 0.0
    )

    # Tracked fields accuracy: (total_extracted_fields - unique_corrected_fields) / total_extracted_fields
    total_fields = total_receipts * len(TRACKED_FIELDS)
    corrected_pairs: set[tuple[uuid.UUID, str]] = set()
    total_corrections = 0
    for r in receipts:
        total_corrections += len(r.corrections)
        for c in r.corrections:
            corrected_pairs.add((r.id, c.field_name))

    ocr_accuracy_pct = (
        round(((total_fields - len(corrected_pairs)) / total_fields) * 100.0, 1)
        if total_fields
        else 100.0
    )

    cat_totals: dict[str, dict[str, float | int]] = defaultdict(lambda: {"amount": 0.0, "count": 0})
    active_alerts: list[ActiveAlertItem] = []

    for r in receipts:
        cat_totals[r.category]["amount"] = round(float(cat_totals[r.category]["amount"]) + r.total_amount, 2)
        cat_totals[r.category]["count"] = int(cat_totals[r.category]["count"]) + 1
        for alert in r.alerts:
            if not alert.is_resolved:
                active_alerts.append(
                    ActiveAlertItem(
                        id=alert.id,
                        receipt_id=r.id,
                        merchant_name=r.merchant_name,
                        alert_type=alert.alert_type,
                        severity=alert.severity,
                        message=alert.message,
                        due_date=r.due_date,
                        created_at=alert.created_at,
                    )
                )

    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    active_alerts.sort(key=lambda a: (severity_rank.get(a.severity, 3), a.created_at))

    category_breakdown = sorted(
        [
            CategorySpendItem(category=cat, amount=float(v["amount"]), count=int(v["count"]))
            for cat, v in cat_totals.items()
        ],
        key=lambda item: -item.amount,
    )

    return SummaryMetricsResponse(
        total_receipts=total_receipts,
        verified_receipts=verified_receipts,
        total_spend_php=total_spend,
        unpaid_bills_count=len(unpaid_bills),
        unpaid_bills_total_php=unpaid_total,
        active_alerts_count=len(active_alerts),
        avg_ocr_confidence=avg_conf,
        ocr_accuracy_pct=ocr_accuracy_pct,
        corrections_count=total_corrections,
        category_breakdown=category_breakdown,
        active_alerts=active_alerts,
    )
