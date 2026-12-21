import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from bd_adaptive import AUDIO, ROOTS, adverse, choose, stalled, switch_issue, trial


class AdaptiveTests(unittest.TestCase):
    def test_plateau(self):
        h = []
        for g, v in enumerate([0.8, 1.04, 1.0, 1.08, 1.06, 1.09], 1):
            h.append({"generation": g, "dev": {"speedup": v}, "trigger": g == 3})
            self.assertEqual(stalled(h), g in (2, 6))

    def test_competition(self):
        v = {
            "speedup": 1.4,
            "gain": 1.5,
            "parent_gain": 1.1,
            "p95_ns": [100, 70, 80, 73],
            "n": 24,
            "wins": 15,
            "exact": True,
        }
        s = {"solo": {"dev": dict(v, speedup=1.2)}}
        self.assertEqual(choose(s), "solo")
        for override in (
            {"gain": 1.02},
            {"speedup": 1.23},
            {"wins": 12},
            {"parent_gain": 1},
            {"p95_ns": [100, 71, 80, 73]},
            {"exact": False},
            {},
        ):
            s["cross"] = {"dev": dict(v, **override)}
            self.assertEqual(choose(s), "solo" if override else "cross")

    def test_guard(self):
        f = "def sample(data,enabled=True):\n"
        self.assertTrue(switch_issue(f + " return data"))
        self.assertTrue(
            switch_issue(f + " if not enabled: return data\n if enabled: return data")
        )
        self.assertFalse(switch_issue(f + " return data if enabled else data[:]"))

    def test_four_way(self):
        with TemporaryDirectory() as d:
            for i, r in enumerate(ROOTS + AUDIO):
                prev = {
                    "code": "def sample(data):"
                    + r["oracle"].split("def reference(data):")[1]
                }
                x = {
                    "code": prev["code"].replace(
                        "sample(data):",
                        "sample(data,enabled=True):\n    if enabled: data=data[:]",
                    )
                }
                result = trial(Path(d), str(i), adverse(r), x, prev, "stress")
                self.assertTrue(result["exact"])
                self.assertEqual(len(result["p95_ns"]), 4)
                bad = {
                    "code": x["code"].replace(
                        "if enabled: data=data[:]", "if not enabled: return []"
                    )
                }
                self.assertFalse(
                    trial(Path(d), str(i), r["oracle"], bad, prev, "dev")["exact"]
                )
                with self.assertRaises(ValueError):
                    trial(Path(d), str(i), r["oracle"], x, prev, "dev")

    def test_failed_replay_never_supported(self):
        from bd_adaptive import supported

        self.assertFalse(supported({"exact": False}))

    def test_recorded_trial(self):
        import json
        from statistics import mean

        from bd_adaptive import supported

        archive = json.loads(
            Path(__file__).with_name("adaptive_trial.json").read_text()
        )
        for data in archive.values():
            candidates = [r for r in data["rows"] if "arm" not in r]
            selected = [r for r in candidates if r["selected"]]
            for i in range(2):
                chain = sorted(
                    [r for r in selected if r["line"] == i],
                    key=lambda r: r["generation"],
                )
                self.assertEqual([r["generation"] for r in chain], list(range(1, 11)))
                for j, r in enumerate(chain):
                    self.assertEqual(r["trigger"], stalled(chain[:j]))
                    options = {
                        x["branch"]: x
                        for x in candidates
                        if x["line"] == i and x["generation"] == j + 1
                    }
                    self.assertEqual("cross" in options, r["trigger"])
                    self.assertEqual(r["branch"], choose(options))
                    for x in options.values():
                        self.assertEqual(x["parent"], r["parent"])
                        self.assertEqual(
                            x["replicated"],
                            x["audit"]["valid"]
                            and supported(x["dev"])
                            and supported(x["test"])
                            and x["stress"]["exact"],
                        )
                        if not x["audit"]["valid"]:
                            for key in ("dev", "test", "stress"):
                                self.assertTrue(x["corrected"][key]["exact"])
            for k in "NF":
                self.assertEqual(
                    mean(r[k] for r in selected), data["stats"]["selected"][k]
                )
