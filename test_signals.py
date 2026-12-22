import json
import unittest
from pathlib import Path

from case_map import assemble, reported_course, reported_variant
from pgx import check


class Signals(unittest.TestCase):
    def test_independent_evidence_and_no_variant_escalation(self):
        def load(name):
            return json.loads((Path(__file__).parent / "fixtures" / name).read_text())

        day = load("life/day.json")
        drug = reported_course(day)
        self.assertTrue(drug)
        self.assertFalse(reported_course(day | {"today": "2027-01-02"}))
        variant = load("genome/variant.json")
        self.assertTrue(reported_variant(variant, "mark-demo"))
        self.assertFalse(reported_variant(variant, "other"))
        atlas = load("pathways.json")
        result = check(load("genome/pgx.json"), "mark-demo", "codeine")
        case = assemble(result, drug, True, atlas, "snapshot")
        self.assertEqual([s["level"] for s in case["signals"]], ["alert", "alert", "context"])
        self.assertEqual(case["message"], assemble(result, drug, False, atlas, "snapshot")["message"])
        missing = check({}, "mark-demo", "codeine")
        case = assemble(missing, drug, True, atlas, "snapshot")
        self.assertEqual([s["level"] for s in case["signals"]], ["unknown", "alert", "context"])
        self.assertNotIn("clarithromycin", assemble(result, False, True, atlas, "snapshot")["message"])
