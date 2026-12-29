from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def render_receipt_image(lines: list[str], out_path: Path) -> Path:
    width = 820
    line_height = 42
    padding = 48
    height = padding * 2 + line_height * len(lines) + 24

    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    title_font = _load_font(30)
    body_font = _load_font(24)

    y = padding
    for idx, line in enumerate(lines):
        font = title_font if idx == 0 else body_font
        draw.text((padding, y), line, fill=(15, 23, 42), font=font)
        y += line_height

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def generate_all(output_dir: Path) -> list[Path]:
    today = datetime.now(timezone.utc).date()
    due_soon = (today + timedelta(days=3)).isoformat()
    overdue = (today - timedelta(days=4)).isoformat()
    d1 = (today - timedelta(days=9)).isoformat()
    d2 = (today - timedelta(days=5)).isoformat()
    d3 = (today - timedelta(days=25)).isoformat()
    d4 = (today - timedelta(days=1)).isoformat()

    specs = [
        (
            "01_meralco_electric_bill.png",
            [
                "MERALCO ELECTRIC CO.",
                "BILLING STATEMENT",
                f"BILLING DATE: {d1}",
                f"DUE DATE: {due_soon}",
                "ACCOUNT NO: 4410-8821-09",
                "GENERATION CHARGE      PHP 2,980.50",
                "DISTRIBUTION CHARGE    PHP 1,300.00",
                "TOTAL AMOUNT DUE: PHP 4,280.50",
                "STATUS: UNPAID",
            ],
        ),
        (
            "02_sm_supermarket_receipt.png",
            [
                "SM SUPERMARKET MAKATI",
                "OFFICIAL RECEIPT",
                f"RECEIPT DATE: {d2}",
                "FRESH PRODUCE          PHP 845.25",
                "PANTRY ESSENTIALS      PHP 1,300.50",
                "GRAND TOTAL: PHP 2,145.75",
                "STATUS: PAID",
            ],
        ),
        (
            "03_pldt_fiber_bill.png",
            [
                "PLDT HOME FIBER",
                "STATEMENT OF ACCOUNT",
                f"BILLING DATE: {d3}",
                f"DUE DATE: {overdue}",
                "FIBER UNLI PLAN 1699   PHP 1,699.00",
                "TOTAL AMOUNT DUE: PHP 1,699.00",
                "STATUS: UNPAID",
            ],
        ),
        (
            "04_cafe_arabica_dining.png",
            [
                "CAFE ARABICA MANILA",
                "OFFICIAL RECEIPT",
                f"RECEIPT DATE: {d4}",
                "ICED SPANISH LATTE     PHP 245.00",
                "CHICKEN PESTO PASTA    PHP 440.00",
                "GRAND TOTAL: PHP 685.00",
                "STATUS: PAID",
            ],
        ),
    ]

    paths: list[Path] = []
    for filename, lines in specs:
        paths.append(render_receipt_image(lines, output_dir / filename))
    return paths


def upload_receipts(paths: list[Path], api_url: str) -> None:
    base = api_url.rstrip("/")
    with httpx.Client(timeout=30.0) as client:
        for path in paths:
            with path.open("rb") as fh:
                resp = client.post(
                    f"{base}/api/receipts/upload",
                    files={"file": (path.name, fh, "image/png")},
                )
                resp.raise_for_status()
                data = resp.json()
                print(
                    f"Uploaded {path.name} -> merchant={data['merchant_name']!r}, "
                    f"category={data['category']}, amount=PHP {data['total_amount']:,.2f}, "
                    f"conf={data['ocr_confidence']}%, alerts={len(data['alerts'])}"
                )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 4 synthetic PHP receipt/bill PNGs.")
    parser.add_argument(
        "--output-dir",
        default=str(REPO_ROOT / "sample_receipts"),
        help="Directory to write synthetic receipt PNGs.",
    )
    parser.add_argument(
        "--upload",
        default=None,
        help="Optional backend API URL (e.g., http://localhost:8000) to upload generated receipts.",
    )
    args = parser.parse_args()

    paths = generate_all(Path(args.output_dir))
    print(f"Generated {len(paths)} synthetic receipts in {args.output_dir}")
    if args.upload:
        upload_receipts(paths, args.upload)


if __name__ == "__main__":
    main()
