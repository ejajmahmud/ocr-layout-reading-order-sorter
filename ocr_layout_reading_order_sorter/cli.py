"""CLI entrypoint for ocr-layout-reading-order-sorter."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import LayoutSortError, sort_ocr_payload


def _demo_payload() -> Dict[str, Any]:
    return {
        "min_gap_x": 20.0,
        "min_gap_y": 12.0,
        "boxes": [
            {"id": "r2", "text": "Right column paragraph 2.", "x1": 340, "y1": 160, "x2": 560, "y2": 190},
            {"id": "l1", "text": "Left column paragraph 1.", "x1": 40, "y1": 100, "x2": 260, "y2": 130},
            {"id": "hdr", "text": "Quarterly Research Brief", "x1": 40, "y1": 20, "x2": 560, "y2": 60, "role": "header"},
            {"id": "r1", "text": "Right column paragraph 1.", "x1": 340, "y1": 100, "x2": 560, "y2": 130},
            {"id": "l2", "text": "Left column paragraph 2.", "x1": 40, "y1": 160, "x2": 260, "y2": 190},
        ],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ocr-layout-reading-order-sorter",
        description="Reconstruct multi-column reading order from OCR bounding boxes via recursive XY-cut.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in 2-column+header XY-cut demo")
    parser.add_argument("--input", type=str, help="Path to JSON OCR boxes payload")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.demo:
        report = sort_ocr_payload(_demo_payload())
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(report.ordered_text)
        return 0

    if not args.input:
        parser.error("Provide --input <path> or --demo")

    try:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        report = sort_ocr_payload(payload)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, LayoutSortError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.ordered_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
