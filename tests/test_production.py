import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from engine import ROOT, Simulation


class ProductionMultiplierTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.config = Path(self.directory.name) / "config.vars"
        self.example = (ROOT / ".vars.example").read_text(encoding="utf-8")

    def simulation(self, config):
        self.config.write_text(config, encoding="utf-8")
        return Simulation("test", 1, 42, config_path=self.config)

    def test_batch_preserves_inputs_and_charges_partial_batch(self):
        simulation = self.simulation(self.example)
        city = simulation.cities["Alexandria"]
        city["workshops"] = ["Mill"]
        city["stocks"] = {item["name"]: 0 for item in simulation.items}
        city["stocks"]["Grain"] = 150
        simulation.swing = {"Alexandria": {item["name"]: 1 for item in simulation.items}}
        simulation.bounds = {"Alexandria": {
            item["name"]: {"upper": 1000} for item in simulation.items
        }}
        simulation.round_produced = defaultdict(int)
        quotas = {"Mill": 4}

        used = simulation._production_phase(1, "Alexandria", 4, quotas)

        self.assertEqual(used, 4)
        self.assertEqual(quotas["Mill"], 0)
        self.assertEqual(city["stocks"]["Grain"], 0)
        self.assertEqual(city["stocks"]["Flour"], 150)
        self.assertEqual(simulation.round_produced["Flour"], 150)
        self.assertIn("crafted 100 Flour", simulation.logs[0])
        self.assertIn("crafted 50 Flour", simulation.logs[1])

    def test_raw_generation_is_scaled_and_old_configs_remain_at_one(self):
        scaled = self.simulation(self.example).run()
        old_config = "\n".join(
            line for line in self.example.splitlines()
            if not line.startswith(("RAW_GENERATION_MULT=", "WORKSHOP_BATCH_SIZE="))
        )
        baseline = self.simulation(old_config).run()
        explicit_one = self.simulation(
            self.example.replace("RAW_GENERATION_MULT=100", "RAW_GENERATION_MULT=1")
            .replace("WORKSHOP_BATCH_SIZE=100", "WORKSHOP_BATCH_SIZE=1")
        ).run()
        self.assertEqual(scaled["snapshots"][0]["global_items"]["Grain"]["produced"], 9000)
        self.assertEqual(baseline["snapshots"][0]["global_items"]["Grain"]["produced"], 90)
        self.assertEqual(baseline["snapshots"], explicit_one["snapshots"])
        self.assertEqual(baseline["trades"], explicit_one["trades"])

    def test_invalid_multipliers_are_rejected(self):
        for key in ("RAW_GENERATION_MULT", "WORKSHOP_BATCH_SIZE"):
            for value in ("0", "1.5", "nan"):
                with self.subTest(key=key, value=value):
                    with self.assertRaisesRegex(ValueError, key):
                        self.simulation(self.example.replace(f"{key}=100", f"{key}={value}"))


if __name__ == "__main__":
    unittest.main()
