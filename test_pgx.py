import json
import unittest
from pathlib import Path

from pgx import check


class CodeineCheck(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "fixtures/genome/pgx.json"
        self.report = json.loads(path.read_text(encoding="utf-8"))

    def test_only_the_point_of_care_warning_leaves_the_worker(self):
        result = check(self.report, "mark-demo", "Codeine")
        self.assertEqual(set(result), {"status", "message", "source"})
        self.assertEqual(result["status"], "alert")
        self.assertIn("consult your doctor before taking codeine", result["message"])
        self.assertNotIn("*1x2", json.dumps(result))
        self.assertEqual(check(self.report, "mark-demo", "other")["status"], "out_of_scope")

    def test_no_inference_from_diplotype_or_another_persons_report(self):
        self.assertEqual(check(self.report, "other", "codeine")["status"], "unresolved")
        original = self.report["genes"][0]
        for change in ({"phenotype": None}, {"ambiguity": ["uncertain copy number"]},
                       {"call_status": "no_call"}, {"specialized_caller": None}):
            with self.subTest(change=change):
                self.report["genes"] = [original | change]
                self.assertEqual(check(self.report, "mark-demo", "codeine")["status"], "unresolved")
