from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps
import pytesseract

CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Utilities", ("meralco", "pldt", "maynilad", "manila water", "converge", "globe", "electric", "fiber", "internet", "water bill")),
    ("Groceries", ("supermarket", "puregold", "robinsons", "grocery", "s&r", "landers", "market", "hypermarket")),
    ("Dining", ("cafe", "coffee", "starbucks", "jollibee", "restaurant", "bistro", "kitchen", "bakery", "dining", "grill")),
    ("Transport", ("grab", "shell", "petron", "caltex", "toll", "autosweep", "easytrip", "fuel", "gasoline", "transport")),
    ("Software", ("aws", "github", "adobe", "openai", "google cloud", "vercel", "notion", "figma", "subscription", "saas")),
]


@dataclass
class ExtractedReceipt:
    merchant_name: str
    category: str
    total_amount: float
    receipt_date: date | None
    due_date: date | None
    is_paid: bool
    raw_ocr_text: str
    ocr_confidence: float


def categorize_merchant(merchant_name: str, raw_text: str = "") -> str:
    haystack = f"{merchant_name} {raw_text}".lower()
    for category, keywords in CATEGORY_RULES:
        if any(kw in haystack for kw in keywords):
            return category
    return "Other"


def _parse_date_str(val: str) -> date | None:
    cleaned = val.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def parse_receipt_text(raw_text: str, ocr_confidence: float = 95.0) -> ExtractedReceipt:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

    # Merchant name: first non-boilerplate header line
    merchant_name = "Unknown Merchant"
    for line in lines[:5]:
        if re.match(r"^(official receipt|statement of account|billing statement|invoice|receipt|tax invoice)$", line, re.I):
            continue
        if len(line) >= 3 and not re.match(r"^[\d\W]+$", line):
            merchant_name = re.sub(r"\s+", " ", line).strip()
            break

    # Extract receipt date and due date
    receipt_date: date | None = None
    due_date: date | None = None

    due_match = re.search(
        r"DUE\s*DATE\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})",
        raw_text,
        re.IGNORECASE,
    )
    if due_match:
        due_date = _parse_date_str(due_match.group(1))

    date_match = re.search(
        r"(?:RECEIPT\s*DATE|BILLING\s*DATE|(?<!DUE\s)DATE)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})",
        raw_text,
        re.IGNORECASE,
    )
    if date_match:
        receipt_date = _parse_date_str(date_match.group(1))

    # Extract total amount (prioritize explicit TOTAL / AMOUNT DUE lines)
    total_amount = 0.0
    amount_patterns = [
        r"(?:TOTAL\s*AMOUNT\s*DUE|AMOUNT\s*DUE|GRAND\s*TOTAL|TOTAL\s*DUE|TOTAL)\s*[:\-]?\s*(?:PHP|PhP|P|₱)?\s*([\d,]+\.\d{2})",
        r"(?:PHP|PhP|₱)\s*([\d,]+\.\d{2})",
    ]
    for pattern in amount_patterns:
        matches = re.findall(pattern, raw_text, re.IGNORECASE)
        if matches:
            try:
                total_amount = float(matches[-1].replace(",", ""))
                break
            except ValueError:
                continue

    # Determine payment status
    is_paid = bool(re.search(r"STATUS\s*[:\-]?\s*PAID|\bPAID\s+IN\s+FULL\b", raw_text, re.IGNORECASE))
    if re.search(r"STATUS\s*[:\-]?\s*UNPAID|\bAMOUNT\s+DUE\b", raw_text, re.IGNORECASE) and not is_paid:
        is_paid = False

    category = categorize_merchant(merchant_name, raw_text)

    return ExtractedReceipt(
        merchant_name=merchant_name,
        category=category,
        total_amount=round(total_amount, 2),
        receipt_date=receipt_date,
        due_date=due_date,
        is_paid=is_paid,
        raw_ocr_text=raw_text.strip(),
        ocr_confidence=round(ocr_confidence, 2),
    )


def run_local_ocr(image_path: str | Path) -> ExtractedReceipt:
    """Run local Tesseract OCR on a receipt image and parse structured fields."""
    img = Image.open(image_path)
    gray = ImageOps.grayscale(img)
    enhanced = ImageOps.autocontrast(gray)

    raw_text = pytesseract.image_to_string(enhanced, config="--psm 6")
    data = pytesseract.image_to_data(enhanced, config="--psm 6", output_type=pytesseract.Output.DICT)

    confidences: list[float] = []
    for conf, word in zip(data.get("conf", []), data.get("text", [])):
        if str(word).strip():
            try:
                c = float(conf)
                if c >= 0:
                    confidences.append(c)
            except (TypeError, ValueError):
                continue

    avg_conf = (sum(confidences) / len(confidences)) if confidences else 0.0
    return parse_receipt_text(raw_text, ocr_confidence=avg_conf)


def evaluate_alerts(
    merchant_name: str,
    total_amount: float,
    due_date: date | None,
    is_paid: bool,
    ocr_confidence: float,
    today: date | None = None,
) -> list[dict[str, str]]:
    """Generate automated workflow alerts based on due dates, spend thresholds, and OCR confidence."""
    ref_today = today or datetime.now(timezone.utc).date()
    alerts: list[dict[str, str]] = []

    if due_date and not is_paid:
        delta = (due_date - ref_today).days
        if delta < 0:
            alerts.append(
                {
                    "alert_type": "overdue",
                    "severity": "critical",
                    "message": f"{merchant_name} bill (₱{total_amount:,.2f}) is overdue by {abs(delta)} day(s) (due {due_date.isoformat()}).",
                }
            )
        elif delta <= 7:
            alerts.append(
                {
                    "alert_type": "due_soon",
                    "severity": "warning",
                    "message": f"{merchant_name} bill (₱{total_amount:,.2f}) is due in {delta} day(s) on {due_date.isoformat()}.",
                }
            )

    if total_amount >= 3000.0:
        alerts.append(
            {
                "alert_type": "high_spend",
                "severity": "info",
                "message": f"High-value expense detected at {merchant_name}: ₱{total_amount:,.2f}.",
            }
        )

    if ocr_confidence < 75.0:
        alerts.append(
            {
                "alert_type": "low_confidence",
                "severity": "warning",
                "message": f"Low OCR confidence ({ocr_confidence:.1f}%) on {merchant_name} — human review recommended.",
            }
        )

    return alerts
