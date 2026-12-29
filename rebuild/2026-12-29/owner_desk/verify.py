"""Run with python3 -I -B verify.py. Synthetic data only."""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
ops = runpy.run_path(str(HERE / "brief.py"), run_name="desk")
render, read = ops["render"], ops["read"]


class Inbox(unittest.TestCase):
    def setUp(self):
        self.data = read(HERE / "example.json")
        self.team = read(HERE.parent / "templates" / "team.json")
        self.team["deskBinding"] = "training/demo1"

    def run_one(self):
        return render(self.data, self.team)

    def test_business_day_and_metrics(self):
        body, audit = self.run_one()
        self.assertIn("2030-06-10", body)
        self.assertNotIn("2030-06-11", body)
        self.assertLess(body.index("C 店"), body.index("B 店"))
        self.assertIn("¥36.33", body)
        self.assertNotIn("待我决定", body)
        self.assertEqual(audit["unverified"], 1)
        self.assertEqual(audit["states"]["D01"], "approved")

    def test_first_decision_only_once(self):
        decision = self.data["history"][0]
        self.data["history"] = [decision, decision]
        body, _ = self.run_one()
        self.assertEqual(body.count("待我决定"), 1)
        self.assertEqual(body.count("D01"), 1)
        self.assertIn("上限 ¥100.00", body)
        self.data["history"].append(dict(decision, status="shown"))
        self.assertNotIn("待我决定", self.run_one()[0])

    def test_decision_in_scope(self):
        for key, value in (("place", "C"), ("version", "some"), ("maxFen", 8888),
                           ("site", "dianping"), ("expires", "2030-06-13")):
            x = self.data["history"][0]
            self.data["history"] = [x, dict(x, status="shown", **{key: value})]
            with self.assertRaises(ValueError):
                self.run_one()

    def test_expired(self):
        self.data["history"] = [dict(self.data["history"][0], expires="2030-06-10")]
        self.assertNotIn("待我决定", self.run_one()[0])

    def test_no_record_is_not_approval(self):
        x = self.data["history"][0]
        for extra in ({"status": "approved"}, {"status": "verified"},
                      {"ref": "X02"}, {"maxFen": 0}, {"maxFen": True}):
            self.data["history"] = [x, dict(x, **extra)]
            with self.assertRaises(ValueError):
                self.run_one()

    def test_approved_not_performed(self):
        self.data["history"].append(dict(self.data["history"][0], status="verified"))
        with self.assertRaises(ValueError):
            self.run_one()

    def test_observed_after_action(self):
        self.data["history"].extend(dict(self.data["history"][0], status=s)
                                    for s in ("performed", "verified"))
        self.assertEqual(self.run_one()[1]["states"]["D01"], "verified")

    def test_zero_missing_and_original(self):
        x = self.data["metrics"][-1]
        self.data["metrics"] = [dict(x, stage="checked")]
        self.assertIn("2 → 0 单", self.run_one()[0])
        self.assertNotIn("每单", self.run_one()[0])
        self.data["metrics"][0]["after"] = None
        self.assertEqual(self.run_one()[0], "")

    def test_ignore_preliminary(self):
        for stage in ("draft", "sent", "delivered", "received"):
            self.data["metrics"] = [dict(self.data["metrics"][0], stage=stage)]
            self.assertEqual(self.run_one()[0], "")

    def test_original_repeat_and_conflict(self):
        body, _ = self.run_one()
        self.data["metrics"] *= 2
        self.assertEqual(body, self.run_one()[0])
        self.data["metrics"].append(dict(self.data["metrics"][0], after=100))
        with self.assertRaises(ValueError):
            self.run_one()

    def test_wrong_scope(self):
        for section in ("metrics", "history"):
            row = self.data[section][0]
            for extra in ({"binding": "training/demo2"}, {"binding": "other/demo1"},
                          {"comments": ""}, {"place": "E1", "site": "dianping"}):
                self.data[section][0] = dict(row, **extra)
                with self.assertRaises(ValueError):
                    self.run_one()
                self.data[section][0] = row
        self.team["channel"]["group"] = True
        with self.assertRaises(ValueError):
            self.run_one()

    def test_only_three_on_screen(self):
        for idx, r in enumerate(self.data["metrics"]):
            r.update(stage="checked", after=idx+11)
        body, audit = self.run_one()
        self.assertEqual(body.count("店 ·"), 3)
        self.assertEqual(len(audit["detailOnly"]), 1)

    def test_date_mismatch(self):
        for baseline in ("2030-06-01", "2030-06-10", "2030-06-11", "2030-02-29"):
            self.data["baseline"] = baseline
            with self.assertRaises(ValueError):
                self.run_one()

    def test_numeric_types(self):
        for val in (False, -1, 0.25, "0"):
            self.data["metrics"][0]["before"] = val
            with self.assertRaises(ValueError):
                self.run_one()

    def test_team_and_entries_unchanged(self):
        original = deepcopy((self.data, self.team))
        self.run_one()
        self.assertEqual(original, (self.data, self.team))


    def test_different_metrics_for_same_site(self):
        item = self.data["metrics"][2]
        self.data["metrics"].append(dict(item, metric="buyers", priority=3, spentFen=None))
        body, audit = self.run_one()
        self.assertEqual(body.count("C 店 · 美团"), 1)
        self.assertIn("购买", audit["detailOnly"][0])
        self.assertIn("每单", body)

    def test_closed_day_only(self):
        self.data["current"] = self.data["asOf"]
        self.data["baseline"] = "2030-06-10"
        with self.assertRaises(ValueError):
            self.run_one()

    def page_case(self):
        tool = runpy.run_path(str(HERE / "compare.py"), run_name="ad_pages")
        return tool["compare"], tool["sample"]()

    def test_missing_date_and_payment(self):
        compare, data = self.page_case()
        rows = compare(data, self.team)
        self.assertEqual(len(rows), 4)
        failed = [r for r in rows if r["gaps"]]
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["gaps"], ["缺花费", "缺报表订单", "2030-06-09趋势缺花费"])
        data["views"][0]["values"].update(data["facts"][0]["values"])
        data["views"][0]["trend"]["2030-06-09"] = 9600
        self.assertFalse(any(r["gaps"] for r in compare(data, self.team)))

    def test_wrong_site_and_not_reopened(self):
        compare, data = self.page_case()
        data["views"][1]["heading"]["site"] = "dianping"
        data["views"][2]["reopened"] = False
        gaps = [s for r in compare(data, self.team) for s in r["gaps"]]
        self.assertIn("页面门店、站点或日期未切对", gaps)
        self.assertIn("未重开", gaps)

    def test_only_one_day_read(self):
        compare, data = self.page_case()
        data["views"].pop()
        data["views"][2]["trend"]["2030-06-10"] = 1101
        gaps = [s for r in compare(data, self.team) for s in r["gaps"]]
        self.assertIn("未核页面", gaps)
        self.assertIn("2030-06-10趋势花费不符", gaps)

    def test_missing_is_not_a_real_zero(self):
        compare, data = self.page_case()
        data["facts"][-1]["values"]["orders"] = None
        issues = [s for r in compare(data, self.team) for s in r["gaps"]]
        self.assertIn("报表订单页面有值但原表未核", issues)

    def test_view_version_and_partner(self):
        for extra in ({"place": "E2"}, {"site": "laike"}, {"binding": "other/demo1"},
                      {"source": "MAd1"}, {"day": "2030-06-11"}, {"reopened": 1}):
            compare, data = self.page_case()
            data["views"][0].update(extra)
            with self.assertRaises(ValueError):
                compare(data, self.team)

    def test_amounts_are_integer_minor_units(self):
        compare, data = self.page_case()
        for val in (False, -4, 11.99, "5"):
            data["views"][1]["values"]["spentFen"] = val
            with self.assertRaises(ValueError):
                compare(data, self.team)

if __name__ == "__main__":
    unittest.main()
