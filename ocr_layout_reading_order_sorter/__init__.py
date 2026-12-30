"""OCR Layout Reading Order Sorter using recursive XY-cut spatial partitioning."""
from .core import (
    LayoutSortError,
    LayoutSortReport,
    OcrBox,
    OrderedBlock,
    sort_ocr_layout,
    sort_ocr_payload,
)

__version__ = "0.1.0"
__all__ = [
    "LayoutSortError",
    "LayoutSortReport",
    "OcrBox",
    "OrderedBlock",
    "sort_ocr_layout",
    "sort_ocr_payload",
]
