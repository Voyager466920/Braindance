import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import bd_depth as bd


class Depth(unittest.TestCase):
    def test_minimum(self):
        with (
            patch(
                "sys.argv",
                [
                    "depth",
                    "--task",
                    "t",
                    "--papers",
                    "p",
                    "--run",
                    "r",
                    "--rounds",
                    "9",
                ],
            ),
            self.assertRaises(SystemExit),
        ):
            bd.main()

    def test_real_measurements(self):
        for root in bd.ROOTS:
            oracle = root["oracle"]
            code = "def sample(data):" + oracle.split("def reference(data):")[1]
            trial = bd.measure(oracle, code, "dev")
            self.assertTrue(trial["summary"]["exact"])
            self.assertEqual(len(trial["raw"]), 24)
            for _, ref, child in trial["raw"]:
                self.assertEqual(len(ref), 6)
                self.assertEqual(len(child), 6)
                self.assertGreater(min(ref + child), 0)

    def test_bad_outputs_and_forbidden_import(self):
        for code in (
            "def sample(data): return [1]",
            "import os\ndef sample(data):return []",
            "def sample(data): return reference(data)",
        ):
            self.assertFalse(
                bd.measure(bd.ROOTS[0]["oracle"], code, "dev")["summary"]["exact"]
            )

    def test_ten_links_and_crossover(self):
        with TemporaryDirectory() as tmp:
            a = SimpleNamespace(
                run=Path(tmp), every=3, engine="local", exchange=True, repairs=2
            )
            cfg = {
                "roots": bd.ROOTS,
                "task": "test",
                "papers": [{"title": "a", "abstract": "b"}],
                "every": 3,
            }
            for i, r in enumerate(bd.ROOTS):
                bd.founder(a, "on", i, r)
            for g in range(1, 11):
                for i, root in enumerate(bd.ROOTS):
                    d = bd.folder(a, "on", i, g)
                    d.mkdir(exist_ok=True)
                    x = {
                        "title": "title",
                        "mechanism": "mechanism",
                        "delta": "delta",
                        "assumptions": "test",
                        "experiment": "test",
                        "metric": "test",
                        "nearest": "https://example.org",
                        "code": "def sample(data):\n    check = "
                        + str(g)
                        + root["oracle"].split("def reference(data):")[1],
                    }
                    bd.save(d / "candidate0.json", x)
                    bd.step(a, cfg, "", "on", i, g)
            for i in range(2):
                rows = bd.chain(a, cfg, "on", i, 10)
                self.assertEqual(len(rows), 10)
                self.assertEqual(
                    [r["generation"] for r in rows if r["donor"]], [3, 6, 9]
                )
            path = bd.folder(a, "on", 0, 5) / "row.json"
            row = bd.read(path)
            row["parent"] = "bad"
            bd.save(path, row)
            with self.assertRaises(ValueError):
                bd.chain(a, cfg, "on", 0, 10)

    def test_device_log(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            x = {"title": "fixed"}
            with self.assertRaises(SystemExit):
                bd.device_measurement(d, "htp", x, "dev")
            req = bd.read(d / "dev-device.request.json")
            data = dict(
                **req,
                reference_ns=[100] * 30,
                candidate_ns=[90] * 30,
                reference_success=29,
                candidate_success=28,
            )
            bd.save(d / "dev-device.json", data)
            self.assertFalse(
                bd.viable_timing(
                    {"hardware": bd.device_measurement(d, "htp", x, "dev")}
                )
            )
            data["candidate_success"] = 29
            bd.save(d / "dev-device.json", data)
            self.assertTrue(
                bd.viable_timing(
                    {"hardware": bd.device_measurement(d, "htp", x, "dev")}
                )
            )
            with self.assertRaises(ValueError):
                bd.device_measurement(d, "htp", {}, "dev")

    def test_stress(self):
        for root in bd.ROOTS:
            code = "def sample(data):" + root["oracle"].split("def reference(data):")[1]
            trial = bd.measure(bd.stress_oracle(root), code, "stress")
            self.assertTrue(trial["summary"]["exact"])
            self.assertEqual(len(trial["raw"]), 48)
