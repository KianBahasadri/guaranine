"""Validate dashboard Finance rendering with synthetic aggregate data only."""

import copy
import importlib.util
import io
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("pos_finance", ROOT / "scripts/update-pos-finance.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class FinanceSnapshotTests(unittest.TestCase):
    def fixture(self):
        return {
            "period_start": "2000-01-01",
            "period_end": "2000-01-25",
            "currency": "CAD",
            "coverage": "partial",
            "source_as_of": None,
            "categories": [
                {"category": f"Synthetic category {index}", "amount": f"{index}.00"}
                for index in range(9)
            ],
        }

    def parse(self, data):
        return MODULE.read_snapshot(io.StringIO(json.dumps(data)))

    def test_updates_both_templates_without_mutating_other_content(self):
        snapshot = self.parse(self.fixture())
        self.assertEqual(len(snapshot[-1]), 8)
        for uid in MODULE.UIDS:
            with self.subTest(uid=uid):
                dashboard = json.loads((ROOT / "kubernetes/dashboards" / (uid + ".json")).read_text())
                original = copy.deepcopy(dashboard)
                MODULE.update_panel(dashboard, snapshot, uid)
                finance = next(panel for panel in dashboard["panels"] if panel["id"] == 12)
                self.assertIn("data:image/svg+xml;base64,", finance["options"]["content"])
                self.assertIn("Partial coverage · Source freshness unknown", finance["options"]["content"])
                self.assertNotIn("Synthetic category 0<", finance["options"]["content"])
                self.assertEqual(len(dashboard["panels"]), len(original["panels"]))
                for new, old in zip(dashboard["panels"], original["panels"]):
                    if new["id"] != 12:
                        self.assertEqual({k: v for k, v in new.items() if k != "gridPos"},
                                         {k: v for k, v in old.items() if k != "gridPos"})
                updated = copy.deepcopy(dashboard)
                MODULE.update_panel(dashboard, snapshot, uid)
                self.assertEqual(dashboard, updated)

    def test_rejects_raw_records_and_invalid_amounts(self):
        for invalid in ({"transaction_id": "synthetic"}, {"amount": "-1.00"},
                        {"amount": "NaN"}, {"amount": "1.002"}):
            with self.subTest(invalid=invalid):
                data = self.fixture()
                data["categories"][0].update(invalid)
                with self.assertRaises(ValueError):
                    self.parse(data)

    def test_no_zero_donut_and_escapes_markup(self):
        data = self.fixture()
        data["categories"] = [{"category": "<Synthetic>", "amount": "0.00"}]
        empty = MODULE.render(self.parse(data), "", MODULE.UIDS[0])
        self.assertNotIn("data:image/svg+xml", empty)
        data["categories"][0]["amount"] = "1.00"
        content = MODULE.render(self.parse(data), "", MODULE.UIDS[0])
        self.assertIn("&lt;Synthetic&gt;", content)
        self.assertNotIn("<Synthetic>", content)
