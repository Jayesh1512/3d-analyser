"""Tests for shared upload analysis service."""

from __future__ import annotations

import unittest
from pathlib import Path

from three_d_analyser.analyze_service import analyze_uploaded_model


FIXTURES_DIR = Path(__file__).parent / "fixtures"


class AnalyzeServiceTests(unittest.TestCase):
    def test_analyze_uploaded_obj_returns_csv_payload(self) -> None:
        content = (FIXTURES_DIR / "square.obj").read_bytes()
        payload = analyze_uploaded_model(content, "square.obj")

        self.assertEqual(payload["filename"], "square.obj")
        self.assertEqual(payload["yaml_filename"], "square.yaml")
        self.assertEqual(payload["csv_filename"], "square.csv")
        self.assertIn("metadata:", payload["yaml"])
        self.assertIn("Category", payload["csv"])
        self.assertIn("Body1", payload["csv"])


if __name__ == "__main__":
    unittest.main()
