from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

import app.main as main_module  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.ocr import ExtractedReceipt, categorize_merchant, evaluate_alerts, parse_receipt_text  # noqa: E402


def test_parse_receipt_text_meralco_bill():
    sample = """
    MERALCO ELECTRIC CO.
    BILLING STATEMENT
    BILLING DATE: 2026-12-20
    DUE DATE: 2027-01-02
    TOTAL AMOUNT DUE: PHP 4,280.50
    STATUS: UNPAID
    """
    parsed = parse_receipt_text(sample, ocr_confidence=96.4)
    assert parsed.merchant_name == "MERALCO ELECTRIC CO."
    assert parsed.category == "Utilities"
    assert parsed.total_amount == pytest.approx(4280.50)
    assert parsed.receipt_date == date(2026, 12, 20)
    assert parsed.due_date == date(2027, 1, 2)
    assert parsed.is_paid is False


@pytest.mark.parametrize(
    ("merchant", "expected"),
    [
        ("PLDT HOME FIBER", "Utilities"),
        ("SM SUPERMARKET MAKATI", "Groceries"),
        ("CAFE ARABICA MANILA", "Dining"),
        ("SHELL GAS STATION", "Transport"),
        ("GITHUB COPILOT SUBSCRIPTION", "Software"),
        ("LOCAL HARDWARE SHOP", "Other"),
    ],
)
def test_categorize_merchant(merchant: str, expected: str):
    assert categorize_merchant(merchant) == expected


def test_evaluate_alerts_generates_overdue_and_high_spend():
    alerts = evaluate_alerts(
        merchant_name="MERALCO ELECTRIC CO.",
        total_amount=4280.50,
        due_date=date(2026, 12, 20),
        is_paid=False,
        ocr_confidence=94.0,
        today=date(2026, 12, 29),
    )
    types = {a["alert_type"] for a in alerts}
    assert "overdue" in types
    assert "high_spend" in types


def test_upload_correction_and_summary_metrics(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    monkeypatch.setattr(main_module, "engine", engine)
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(
        main_module,
        "run_local_ocr",
        lambda _path: ExtractedReceipt(
            merchant_name="PLDT HOME FIBER",
            category="Utilities",
            total_amount=1699.00,
            receipt_date=date(2026, 12, 1),
            due_date=date(2026, 12, 20),
            is_paid=False,
            raw_ocr_text="PLDT HOME FIBER\nTOTAL AMOUNT DUE: PHP 1,699.00",
            ocr_confidence=95.5,
        ),
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok", "database": "connected"}

        upload = client.post(
            "/api/receipts/upload",
            files={"file": ("bill.png", b"fake-png-bytes", "image/png")},
        )
        assert upload.status_code == 201
        receipt = upload.json()
        assert receipt["merchant_name"] == "PLDT HOME FIBER"
        assert len(receipt["alerts"]) >= 1

        # Apply human-in-the-loop correction on 1 of 5 tracked fields -> 80.0% accuracy
        patch = client.patch(
            f"/api/receipts/{receipt['id']}",
            json={"total_amount": 1799.00, "is_paid": True},
        )
        assert patch.status_code == 200
        updated = patch.json()
        assert updated["status"] == "verified"
        assert len(updated["corrections"]) == 1

        summary = client.get("/api/metrics/summary").json()
        assert summary["total_receipts"] == 1
        assert summary["verified_receipts"] == 1
        assert summary["total_spend_php"] == pytest.approx(1799.00)
        assert summary["ocr_accuracy_pct"] == pytest.approx(80.0)
        assert summary["corrections_count"] == 1

    app.dependency_overrides.clear()
    engine.dispose()
