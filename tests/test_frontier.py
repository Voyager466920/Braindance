import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import bd_frontier as f
from tests import RECORDS


class FrontierTests(unittest.TestCase):
    def test_probe_stays_in_domain(self):
        r = f.SENSOR[0]
        prev = {
            "code": "def sample(data):" + r["oracle"].split("def reference(data):")[1]
        }
        code = prev["code"].replace(
            "sample(data):", "sample(data,enabled=True):\n    if enabled: data=data[:]"
        )
        for valid, val in [(True, 2047), (False, 2048)]:
            oracle = f.probe(
                r, f"def transform(data):\n    return [[{val}]*96,data[1]]"
            )
            got = f.base.measure(oracle, code, prev["code"], "probe-dev")
            self.assertEqual(got["summary"]["exact"], valid)
            if valid:
                self.assertEqual(len(got["raw"]), 24)
        for bad in [
            "def reference(data):return data",
            "def transform(data):return normal(1)",
            "broken",
        ]:
            with self.assertRaises(ValueError):
                f.probe(r, bad)

    def test_novelty_ignores_cosmetic_renaming(self):
        v = {"speedup": 1, "gain": 1, "parent_gain": 1, "wins": 12, "n": 24}

        def rep(code):
            return f.features({"code": code}, v)

        a = rep("def sample(x):return sum(x)")
        b = rep("def sample(abc):return sum(abc)")
        c = rep("def sample(x):return [v+1 for v in x]")
        self.assertEqual(f.distance(a, b), 0)
        self.assertGreater(f.distance(a, c), 0)
        self.assertEqual(f.distance(a, c), f.distance(c, a))

    def test_reuse_failed_unselected_branch_once(self):
        with tempfile.TemporaryDirectory() as d:
            a = SimpleNamespace(run=Path(d))
            p = f.Policy(a, {})
            for i in range(1, 4):
                directory = f.folder(a, "", 0, i)
                directory.mkdir(parents=True)
                item = {"distance": i / 10, "stone": None, "dev": {"exact": False}}
                options = {"solo": item}
                if i == 1:
                    options["cross"] = dict(item, distance=0.8)
                if i == 2:
                    item["stone"] = "g1/cross"
                f.save(directory / "row.json", {"options": options})
            self.assertEqual(p.memory(0, 2)[1], "g1/cross")
            self.assertEqual(p.memory(0, 3)[1], "g2/solo")
            self.assertEqual(p.memory(0, 4)[0][0], "g1/cross")

    def test_objectives(self):
        v = {"speedup": 1.3, "p95_ns": [200, 100], "wins": 3, "n": 4}
        self.assertEqual(
            [f.score(v, k) for k in ("tail", "coverage", "median")], [2, 0.75, 1.3]
        )

    def test_control_compatibility(self):
        p = f.Policy(None, {})
        a = {"dev": {"exact": False, "speedup": 1.3}}
        self.assertEqual(p.select({"solo": a, "cross": a}), "solo")

    def test_holdout_on_all_roots(self):
        from bd_depth import measure

        for topic, roots in (("sensor", f.SENSOR), ("vla", f.ROOTS)):
            for i, root in enumerate(roots):
                code = (
                    "def sample(data):"
                    + root["oracle"].split("def reference(data):")[1]
                )
                result = measure(f.shifted(topic, i), code, "test")["summary"]
                self.assertTrue(result["exact"], result)
                self.assertEqual(result["n"], 48)

    def test_replay_is_bound_to_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            code = (
                "def sample(data):"
                + f.SENSOR[1]["oracle"].split("def reference(data):")[1]
            )
            row = {"line": 1, "proposal": {"code": code}}
            f.save(d / "key.json", {"R024": row})
            f.replay(d / "key.json", "sensor", d / "out")
            row["proposal"]["code"] += "\n"
            f.save(d / "key.json", {"R024": row})
            with self.assertRaises(ValueError):
                f.replay(d / "key.json", "sensor", d / "out")

    def test_prevents_mixed_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            r = {
                "line": 0,
                "generation": 1,
                "selected": True,
                "branch": "solo",
                "proposal": {},
                "dev": {},
                "test": {},
                "stress": {},
            }
            cfg = {"roots": f.SENSOR, "task": "x", "rounds": 1, "papers": []}
            for arm in ("aris", "adaptive", "frontier"):
                f.save(
                    d / arm,
                    {"config": dict(cfg, task=arm), "rows": [r, dict(r, line=1)]},
                )
            a = SimpleNamespace(
                aris=d / "aris",
                adaptive=d / "adaptive",
                frontier=d / "frontier",
                backend="codex",
                topic="sensor",
            )
            from unittest.mock import patch

            with (
                patch.object(f.bd_aris, "verify"),
                patch.object(
                    f.bd_aris, "catalog", return_value={"novelty-check": d / "aris"}
                ),
                self.assertRaisesRegex(ValueError, "Mismatched baseline"),
            ):
                f.compare(a)

    def test_recorded_comparison(self):
        import json
        from statistics import mean

        stored = json.loads((RECORDS / "frontier_trial.json").read_text())
        for topic, table in stored.items():
            self.assertEqual(topic, table["topic"])
            self.assertEqual(len(table["rows"]), 60)
            for name, summary in table["stats"].items():
                rows = [x for x in table["rows"].values() if x["method"] == name]
                self.assertEqual(len(rows), 20)
                for key in "NF":
                    self.assertEqual(summary[key], mean(x[key] for x in rows))
                    for x in rows:
                        self.assertEqual(
                            x[key], mean(x["reviews"][j][key] for j in "AB")
                        )
                for key in ["exact", "verified", "qualified"]:
                    self.assertEqual(summary[key], sum(x[key] for x in rows))
                for x in rows:
                    if x["shift"]["exact"]:
                        self.assertEqual(x["shift"]["n"], 48)
                    if x["qualified"]:
                        self.assertTrue(x["verified"] and min(x["N"], x["F"]) >= 60)
                if name == "v0.11":
                    for i in range(2):
                        line = sorted(
                            [x for x in rows if x["line"] == i],
                            key=lambda x: x["generation"],
                        )
                        self.assertEqual(
                            [x["generation"] for x in line], list(range(1, 11))
                        )
                        self.assertEqual(len({x["hash"] for x in line}), 10)
                        for x in line:
                            self.assertTrue(x["probe_dev"]["exact"])
                            if x["stone"]:
                                self.assertIn(x["stone"], x["question"]["lesson"])
                                self.assertLess(
                                    int(x["stone"].split("/")[0][1:]), x["generation"]
                                )
