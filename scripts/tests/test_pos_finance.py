"""Validate dashboard Finance rendering with synthetic aggregate data only."""

import copy
import csv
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
                footer = next(panel for panel in dashboard["panels"] if panel["id"] == 17)
                self.assertEqual(finance["type"], "piechart")
                self.assertEqual(finance["options"]["pieType"], "donut")
                self.assertEqual(finance["gridPos"]["w"], 12)
                self.assertEqual(finance["options"]["legend"]["placement"], "right")
                self.assertEqual(finance["options"]["legend"]["values"], ["value", "percent"])
                parsed = list(csv.reader(io.StringIO(finance["targets"][0]["csvContent"])))
                self.assertEqual(len(parsed), 2)
                self.assertEqual(parsed[0], [name for name, _ in snapshot[-1]])
                self.assertEqual(parsed[1], [format(amount, ".2f") for _, amount in snapshot[-1]])
                self.assertIn("Partial coverage · Source freshness unknown", footer["options"]["content"])
                self.assertEqual(len(dashboard["panels"]), len(original["panels"]) + 1)
                for old in original["panels"]:
                    if old["id"] == 12:
                        continue
                    new = next(panel for panel in dashboard["panels"] if panel["id"] == old["id"])
                    self.assertEqual({k: v for k, v in new.items() if k != "gridPos"},
                                     {k: v for k, v in old.items() if k != "gridPos"})
                    if old["id"] < 10:
                        self.assertEqual(new["gridPos"], old["gridPos"])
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

    def test_no_zero_donut_and_csv_quoting(self):
        data = self.fixture()
        data["categories"] = [{"category": "Synthetic, test", "amount": "0.00"}]
        finance, _ = MODULE.panel_models(self.parse(data), MODULE.UIDS[0])
        self.assertEqual(finance["type"], "text")
        self.assertNotIn("targets", finance)
        data["categories"][0]["amount"] = "1.00"
        finance, _ = MODULE.panel_models(self.parse(data), MODULE.UIDS[0])
        parsed = list(csv.reader(io.StringIO(finance["targets"][0]["csvContent"])))
        self.assertEqual(parsed, [["Synthetic, test"], ["1.00"]])
