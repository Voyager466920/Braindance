import importlib.util
import unittest

import bd_lab
import bd_vla
from tests import RECORDS


class LabTests(unittest.TestCase):
    def test_select(self):
        review = {"N": 82, "S": 76, "F": 68, "D": 61, "critique": "review"}
        m = {"relative": 1, "correct": True}
        quality, gate = bd_lab.grade(review, m)
        self.assertTrue(gate)
        self.assertGreater(bd_lab.grade(review, dict(m, relative=1.2))[0], quality)
        self.assertEqual(bd_lab.grade(review, dict(m, correct=False)), (0, False))
        self.assertFalse(bd_lab.grade(review, dict(m, relative=0.94))[1])
        for key in "NSFD":
            self.assertFalse(bd_lab.grade({**review, key: 59}, m)[1])
            with self.assertRaises(ValueError):
                bd_lab.grade({**review, key: float("nan")}, m)

    def test_bad_samples(self):
        names = ["serial", "overlap", "candidate"]
        x = {"ns": {k: [3] * 20 for k in names}, "max_abs": dict.fromkeys(names, 0)}
        x["ns"]["overlap"] = [2] * 20
        self.assertAlmostEqual(bd_lab.metrics(x, "candidate", 20, 0)["relative"], 2 / 3)
        x["max_abs"]["candidate"] = 1
        self.assertFalse(bd_lab.metrics(x, "candidate", 20, 0)["correct"])
        for value in (0, -1, True, float("inf"), float("nan")):
            x["ns"]["candidate"][0] = value
            with self.assertRaises(ValueError):
                bd_lab.metrics(x, "candidate", 20, 0)

    def test_invalid_plan(self):
        for plan in [
            dict(bd_vla.SERIAL, workers=9),
            dict(bd_vla.SERIAL, tail=2),
            dict(bd_vla.OVERLAP, tile=False),
        ]:
            with self.assertRaises(ValueError):
                bd_vla.validate(plan)

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "install lab extra")
    def test_partial_group_and_tile(self):
        plans = {
            "serial": bd_vla.SERIAL,
            "overlap": bd_vla.OVERLAP,
            "candidate": dict(
                bd_vla.OVERLAP, group=2, workers=2, tail=1, tile=64, fused=False
            ),
        }
        data = bd_lab.benchmark(bd_vla.__file__, plans, 97, 20, 1493)
        self.assertTrue(bd_lab.metrics(data, "candidate", 20, 1e-5)["correct"])

    def test_replay_trial(self):
        from argparse import Namespace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        import bd_aris
        from bd_runtime import save

        if not bd_aris.home().is_dir():
            self.skipTest("Install ARIS")
        data = bd_lab.read((RECORDS / "experiment.json"))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "task").write_text(data["task"])
            save(root / "papers", data["papers"])
            for row in data["search"]:
                gid = row["id"]
                save(root / (gid + "-author.json"), row["proposal"])
                save(root / (gid + "-judge.json"), row["review"])
            for file, entry in data["raw"].items():
                save(root / file, entry)
            args = Namespace(
                run=root,
                task=root / "task",
                papers=root / "papers",
                experiment="vla",
                panel=1,
                capacity=12,
                engine="local",
                replicates=40,
                backend="codex",
                generations=10,
                exchange=True,
                confirm=True,
            )
            with patch.object(bd_lab, "benchmark", side_effect=AssertionError):
                bd_lab.search(args)
            self.assertEqual(bd_lab.read(root / "results.json"), data["search"])
            self.assertEqual(
                bd_lab.read(root / "confirmation.json"), data["confirmation"]
            )

    def test_audit(self):
        from bd_compare import audit

        row = {"correct": True, "wins": 3, "N": 65, "S": 71, "F": 70}
        self.assertTrue(audit(row))
        self.assertFalse(audit(dict(row, S=41)))
        self.assertFalse(audit(dict(row, wins=2)))
