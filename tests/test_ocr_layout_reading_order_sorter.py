import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from ocr_layout_reading_order_sorter import LayoutSortError, sort_ocr_layout
from ocr_layout_reading_order_sorter.cli import main


class TestOcrLayoutReadingOrderSorter(unittest.TestCase):
    def test_header_and_two_column_xy_cut(self):
        boxes = [
            {"id": "r2", "text": "R2", "x1": 340, "y1": 160, "x2": 560, "y2": 190},
            {"id": "l1", "text": "L1", "x1": 40, "y1": 100, "x2": 260, "y2": 130},
            {"id": "hdr", "text": "HDR", "x1": 40, "y1": 20, "x2": 560, "y2": 60},
            {"id": "r1", "text": "R1", "x1": 340, "y1": 100, "x2": 560, "y2": 130},
            {"id": "l2", "text": "L2", "x1": 40, "y1": 160, "x2": 260, "y2": 190},
        ]
        rep = sort_ocr_layout(boxes, min_gap_x=20.0, min_gap_y=12.0)
        self.assertEqual([b["id"] for b in rep.ordered_blocks], ["hdr", "l1", "l2", "r1", "r2"])
        self.assertGreaterEqual(rep.vertical_splits, 1)
        self.assertGreaterEqual(rep.horizontal_splits, 1)

    def test_skewed_same_line_boxes_sorted_left_to_right(self):
        boxes = [
            {"id": "w2", "text": "world", "x1": 120, "y1": 103, "x2": 180, "y2": 123},
            {"id": "w1", "text": "hello", "x1": 40, "y1": 100, "x2": 100, "y2": 120},
        ]
        rep = sort_ocr_layout(boxes, min_gap_x=50.0, min_gap_y=15.0)
        self.assertEqual(rep.ordered_text, "hello\nworld")

    def test_sidebar_and_footer_layout(self):
        boxes = [
            {"id": "ftr", "text": "Footer", "x1": 20, "y1": 400, "x2": 580, "y2": 430},
            {"id": "main", "text": "Main", "x1": 200, "y1": 50, "x2": 580, "y2": 320},
            {"id": "side", "text": "Sidebar", "x1": 20, "y1": 50, "x2": 140, "y2": 320},
        ]
        rep = sort_ocr_layout(boxes, min_gap_x=20.0, min_gap_y=15.0)
        self.assertEqual([b["id"] for b in rep.ordered_blocks], ["side", "main", "ftr"])

    def test_empty_input_returns_empty_report(self):
        rep = sort_ocr_layout([])
        self.assertEqual(rep.box_count, 0)
        self.assertEqual(rep.ordered_text, "")

    def test_invalid_inputs_raise_error(self):
        with self.assertRaises(LayoutSortError):
            sort_ocr_layout([{"id": "bad", "text": "x", "x1": 100, "y1": 0, "x2": 50, "y2": 20}])
        with self.assertRaises(LayoutSortError):
            sort_ocr_layout([], min_gap_x=0)

    def test_cli_demo_and_input(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--demo", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual([b["id"] for b in data["ordered_blocks"]], ["hdr", "l1", "l2", "r1", "r2"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "ocr.json"
            p.write_text(
                json.dumps({"boxes": [{"id": "b1", "text": "Title", "x1": 10, "y1": 10, "x2": 90, "y2": 30}]}),
                encoding="utf-8",
            )
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = main(["--input", str(p), "--json"])
            self.assertEqual(rc2, 0)
            self.assertEqual(json.loads(buf2.getvalue())["ordered_text"], "Title")
