import csv
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from cli import export_run
from engine import ROOT, Simulation


class EssentialPurchaseExperimentTest(unittest.TestCase):
    def make_market(self, demand_target, wealth=100000):
        sim = Simulation("market", 1, 42, config_path=ROOT / ".vars.example",
                         essential_demand_target=demand_target)
        sim.swing = {}
        sim.bounds = {}
        demands = {}
        for name, city in sim.cities.items():
            city["stocks"] = {item["name"]: 0 for item in sim.items}
            city["wealth"] = 0
            sim.swing[name] = {item["name"]: 1 for item in sim.items}
            sim.bounds[name] = {
                item["name"]: {"lower": 10, "upper": 1} for item in sim.items
            }
            demands[name] = {item["name"]: 20 for item in sim.items}
        sim.cities["Venice"]["stocks"]["Bread / Hardtack"] = 9
        sim.cities["Venice"]["wealth"] = wealth
        sim.cities["Venice"]["workshops"] = []
        sim.cities["Alexandria"]["stocks"]["Bread / Hardtack"] = 200
        sim.round_trade_volume = defaultdict(int)
        sim.round_trade_value = defaultdict(int)
        sim.round_trade_count = defaultdict(int)
        return sim, demands

    def test_buyer_and_seller_initiated_trades_use_selected_target(self):
        for enabled, expected in ((False, 1), (True, 11)):
            with self.subTest(enabled=enabled, phase="buy"):
                sim, demands = self.make_market(enabled)
                sim._buy_phase(1, "Venice", 0, {}, demands["Venice"])
                self.assertEqual(sim.cities["Venice"]["stocks"]["Bread / Hardtack"], 9 + expected)
                self.assertEqual(sim.essential_purchase_attempts[0]["purchased"], expected)
            with self.subTest(enabled=enabled, phase="sell"):
                sim, demands = self.make_market(enabled)
                sim._sell_phase(1, "Alexandria", demands)
                self.assertEqual(sim.cities["Venice"]["stocks"]["Bread / Hardtack"], 9 + expected)

    def test_buyer_initiated_affordability_is_recorded_even_when_nothing_bought(self):
        sim, demands = self.make_market(True, wealth=0)
        sim._buy_phase(1, "Venice", 0, {}, demands["Venice"])
        attempt = sim.essential_purchase_attempts[0]
        self.assertEqual(attempt["offered"], 11)
        self.assertEqual(attempt["affordable"], 0)
        self.assertEqual(attempt["purchased"], 0)

    def test_city_item_flows_reconcile_with_trade_and_global_totals(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                sim = Simulation("flows", 3, 42, config_path=ROOT / ".vars.example",
                                 essential_demand_target=enabled)
                initial = {
                    (name, item): quantity for name, city in sim.cities.items()
                    for item, quantity in city["stocks"].items()
                }
                result = sim.run()
                trades = defaultdict(int)
                for trade in result["trades"]:
                    key = (trade["round"], trade["item"])
                    trades[(*key, trade["buyer"])] += trade["qty"]
                    trades[(*key, trade["seller"])] -= trade["qty"]
                totals = defaultdict(lambda: defaultdict(int))
                for row in result["city_item_history"]:
                    key = (row["city"], row["item"])
                    self.assertEqual(row["unmet_demand"], row["demand"] - row["household_consumed"])
                    expected = (
                        initial[key] + row["raw_generated"] + row["recipe_output"]
                        - row["recipe_input_consumed"] - row["household_consumed"]
                        + trades[(row["round"], row["item"], row["city"])]
                    )
                    self.assertEqual(row["end_of_round_stock"], expected)
                    initial[key] = expected
                    total = totals[(row["round"], row["item"])]
                    total["produced"] += row["raw_generated"] + row["recipe_output"]
                    total["consumed"] += row["household_consumed"]
                self.assertEqual(len(result["city_item_history"]), 3 * 8 * 50)
                for row in result["global_history"]:
                    self.assertEqual(totals[(row["round"], row["item"])]["produced"], row["produced"])
                    self.assertEqual(totals[(row["round"], row["item"])]["consumed"], row["consumed"])

    def test_exports_city_item_and_purchase_observations(self):
        result = Simulation("export", 2, 42, config_path=ROOT / ".vars.example",
                            essential_demand_target=True).run()
        with tempfile.TemporaryDirectory() as directory:
            with patch("cli._chart_exports"):
                output = export_run(result, Path(directory))
            with (output / "export_city_items.csv").open(newline="", encoding="utf-8") as source:
                rows = list(csv.DictReader(source))
            with (output / "export_essential_purchase_attempts.csv").open(
                newline="", encoding="utf-8"
            ) as source:
                attempts = list(csv.DictReader(source))
            self.assertEqual(len(rows), len(result["city_item_history"]))
            self.assertEqual(int(rows[0]["demand"]), result["city_item_history"][0]["demand"])
            self.assertEqual(len(attempts), len(result["essential_purchase_attempts"]))


if __name__ == "__main__":
    unittest.main()
