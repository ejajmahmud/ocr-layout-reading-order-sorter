"""Recursive XY-cut spatial partitioning and line-clustered OCR reading-order reconstruction."""
from dataclasses import asdict, dataclass
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple


class LayoutSortError(ValueError):
    """Raised when OCR bounding boxes or XY-cut parameters are invalid."""


@dataclass(frozen=True)
class OcrBox:
    """Single OCR detection box with coordinates and text."""

    id: str
    text: str
    x1: float
    y1: float
    x2: float
    y2: float
    role: str = "body"
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if not self.id:
            raise LayoutSortError("OcrBox id must be non-empty.")
        if self.x1 > self.x2 or self.y1 > self.y2:
            raise LayoutSortError(f"Invalid OcrBox bounds for {self.id}.")

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def width(self) -> float:
        return self.x2 - self.x1


@dataclass(frozen=True)
class OrderedBlock:
    """OCR block annotated with reconstructed reading-order index and region tag."""

    order_index: int
    id: str
    text: str
    x1: float
    y1: float
    x2: float
    y2: float
    role: str
    region: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class LayoutSortReport:
    """Sorted reading-order output and structural XY-cut metrics."""

    box_count: int
    cut_depth: int
    vertical_splits: int
    horizontal_splits: int
    ordered_blocks: List[Dict[str, Any]]
    ordered_text: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _find_best_gutter(intervals: List[Tuple[float, float]], min_gap: float) -> Optional[Tuple[float, float]]:
    """Merge overlapping 1D intervals and return the widest whitespace gap >= min_gap."""
    if len(intervals) < 2:
        return None
    sorted_iv = sorted(intervals, key=lambda iv: (iv[0], iv[1]))
    merged: List[List[float]] = [[sorted_iv[0][0], sorted_iv[0][1]]]
    for start, end in sorted_iv[1:]:
        if start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1][1] = end
        else:
            merged.append([start, end])

    best_gap: Optional[Tuple[float, float]] = None
    best_width = min_gap
    for i in range(len(merged) - 1):
        gap_start = merged[i][1]
        gap_end = merged[i + 1][0]
        gap_w = gap_end - gap_start
        if gap_w >= best_width:
            best_width = gap_w
            best_gap = ((gap_start + gap_end) / 2.0, gap_w)
    return best_gap


def _sort_leaf_lines(boxes: List[OcrBox], y_tolerance: float) -> List[OcrBox]:
    """Sort a leaf region top-to-bottom while clustering slightly skewed same-line boxes left-to-right."""
    if len(boxes) <= 1:
        return list(boxes)
    by_y = sorted(boxes, key=lambda b: ((b.y1 + b.y2) / 2.0, b.x1))
    lines: List[List[OcrBox]] = []
    for box in by_y:
        mid_y = (box.y1 + box.y2) / 2.0
        if not lines:
            lines.append([box])
            continue
        prev_mid_y = sum((b.y1 + b.y2) / 2.0 for b in lines[-1]) / len(lines[-1])
        if abs(mid_y - prev_mid_y) <= y_tolerance:
            lines[-1].append(box)
        else:
            lines.append([box])
    ordered: List[OcrBox] = []
    for line in lines:
        line.sort(key=lambda b: (b.x1, b.y1))
        ordered.extend(line)
    return ordered


def _coerce_boxes(boxes: Sequence[Any]) -> List[OcrBox]:
    out: List[OcrBox] = []
    for idx, b in enumerate(boxes):
        if isinstance(b, OcrBox):
            out.append(b)
        elif isinstance(b, dict):
            out.append(
                OcrBox(
                    id=str(b.get("id", f"box_{idx}")),
                    text=str(b["text"]),
                    x1=float(b["x1"]),
                    y1=float(b["y1"]),
                    x2=float(b["x2"]),
                    y2=float(b["y2"]),
                    role=str(b.get("role", "body")),
                    confidence=float(b.get("confidence", 1.0)),
                )
            )
        else:
            raise LayoutSortError("Each OCR item must be an OcrBox or dict.")
    return out


def sort_ocr_layout(
    boxes: Sequence[Any],
    min_gap_x: float = 18.0,
    min_gap_y: float = 12.0,
) -> LayoutSortReport:
    """Reconstruct human reading order from OCR boxes using recursive XY-cut partitioning."""
    if min_gap_x <= 0 or min_gap_y <= 0:
        raise LayoutSortError("min_gap_x and min_gap_y must be positive.")

    ocr_boxes = _coerce_boxes(boxes)
    if not ocr_boxes:
        return LayoutSortReport(0, 0, 0, 0, [], "")

    heights = [b.height for b in ocr_boxes if b.height > 0]
    y_tol = 0.5 * median(heights) if heights else 6.0
    stats = {"max_depth": 0, "x_cuts": 0, "y_cuts": 0}
    ordered_pairs: List[Tuple[OcrBox, str]] = []

    def xy_cut(subset: List[OcrBox], depth: int, region: str) -> None:
        if depth > stats["max_depth"]:
            stats["max_depth"] = depth
        if len(subset) <= 1:
            for item in subset:
                ordered_pairs.append((item, region))
            return

        y_gap = _find_best_gutter([(b.y1, b.y2) for b in subset], min_gap_y)
        x_gap = _find_best_gutter([(b.x1, b.x2) for b in subset], min_gap_x)

        # Prefer horizontal Y-cut when a clean band separator exists (keeps full-width headers/footers intact)
        if y_gap is not None and (x_gap is None or y_gap[1] >= x_gap[1] * 0.6):
            cut_y = y_gap[0]
            top = [b for b in subset if (b.y1 + b.y2) / 2.0 < cut_y]
            bottom = [b for b in subset if (b.y1 + b.y2) / 2.0 >= cut_y]
            if top and bottom:
                stats["y_cuts"] += 1
                xy_cut(top, depth + 1, f"{region}.T")
                xy_cut(bottom, depth + 1, f"{region}.B")
                return

        if x_gap is not None:
            cut_x = x_gap[0]
            left = [b for b in subset if (b.x1 + b.x2) / 2.0 < cut_x]
            right = [b for b in subset if (b.x1 + b.x2) / 2.0 >= cut_x]
            if left and right:
                stats["x_cuts"] += 1
                xy_cut(left, depth + 1, f"{region}.L")
                xy_cut(right, depth + 1, f"{region}.R")
                return

        for item in _sort_leaf_lines(subset, y_tol):
            ordered_pairs.append((item, region))

    xy_cut(ocr_boxes, 0, "P")

    blocks = [
        OrderedBlock(
            order_index=idx,
            id=box.id,
            text=box.text,
            x1=box.x1,
            y1=box.y1,
            x2=box.x2,
            y2=box.y2,
            role=box.role,
            region=region,
        )
        for idx, (box, region) in enumerate(ordered_pairs)
    ]
    return LayoutSortReport(
        box_count=len(blocks),
        cut_depth=stats["max_depth"],
        vertical_splits=stats["x_cuts"],
        horizontal_splits=stats["y_cuts"],
        ordered_blocks=[b.to_dict() for b in blocks],
        ordered_text="\n".join(b.text for b in blocks),
    )


def sort_ocr_payload(payload: Dict[str, Any]) -> LayoutSortReport:
    """Sort OCR boxes from a JSON payload."""
    if not isinstance(payload, dict) or "boxes" not in payload:
        raise LayoutSortError("Payload must be a JSON object containing 'boxes'.")
    return sort_ocr_layout(
        boxes=payload["boxes"],
        min_gap_x=float(payload.get("min_gap_x", 18.0)),
        min_gap_y=float(payload.get("min_gap_y", 12.0)),
    )
