import json
import unittest

from demo import finding


class Boundary(unittest.TestCase):
    def test_refuse_unexpected_raw_fields(self):
        for role, extra in (("genome", {"status": "alert", "variant": True, "genes": []}),
                            ("life", {"check_in": True, "wearable_sample": True, "hba1c": True,
                                      "ldl": True, "days_since_checkup": 401, "heart_bpm": 104})):
            with self.subTest(role=role), self.assertRaises(ValueError):
                finding(lambda *args: json.dumps(extra), "linked", role)
