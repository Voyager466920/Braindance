import tempfile
import unittest
from pathlib import Path

from bd_depth import ROOTS
from braindance_research.contracts import (
    TARGETS,
    oracle,
    pipeline,
    trial,
    validate_attack,
)
from braindance_research.credit import rewards
from braindance_research.measurement import benchmark
from braindance_research.ratings import validate_sheet


class ContractTests(unittest.TestCase):
    def test_all_interfaces(self):
        for line, root in enumerate(ROOTS):
            for layout in ("original", "packed"):
                for target in TARGETS:
                    with self.subTest(line=line, layout=layout, target=target):
                        contract = {"layout": layout, "target": target}
                        ref = oracle(line, contract, root["oracle"])
                        # Unpack followed by the exact canonical calculation must agree.
                        funcs = ref[
                            ref.index("def canonical") : ref.index("def sample(seed):")
                        ]
                        funcs += ref[ref.index("def unpack") :]
                        candidate = (
                            funcs + "\ndef sample(data):\n    return reference(data)"
                        )
                        self.assertTrue(
                            benchmark(ref, candidate, "dev")["summary"]["exact"]
                        )

    def test_stage_order_and_both_switches(self):
        with tempfile.TemporaryDirectory() as d:
            source = """def build(state,enabled,legacy):
    p,rows,q=state
    return [rows,p,sum(p)*q]
def run(state,enabled,legacy):
    rows,p,q=state
    return [sum(a*b for a,b in zip(row,p))//q for row in rows]
"""
            x = {
                "stages": ["build", "run"],
                "code": source,
                "contract": {"layout": "original", "target": "all"},
                "reuse": 1,
            }
            with self.assertRaisesRegex(ValueError, "switch"):
                pipeline(x)
            x["code"] = source.replace(
                "    rows,p,q=state",
                "    if not enabled or not legacy:return []\n    rows,p,q=state",
            )
            self.assertFalse(trial(Path(d), 0, x, "dev")["exact"])
            x["code"] = source.replace(
                "    rows,p,q=state",
                "    if not legacy:return []\n    if enabled:state=state[:]\n    rows,p,q=state",
            )
            self.assertFalse(trial(Path(d), 0, x, "dev")["exact"])
            x["code"] = x["code"].replace(
                "not legacy:return []", "not legacy:state=state[:]"
            )
            self.assertTrue(trial(Path(d), 0, x, "dev")["exact"])
            x["stages"].reverse()
            self.assertFalse(trial(Path(d), 0, x, "dev")["exact"])

    def test_attack_cannot_change_oracle_or_return_constant(self):
        for code in (
            "def reference(data):return []",
            "def transform(data):return data",
            "def transform(data):return [[-1]*16,data[1]]",
            "def transform(data):return [[42]*16,[[1]*64]*16]",
        ):
            with self.assertRaises(ValueError):
                validate_attack(1, {"hypothesis": "counterexample", "transform": code})
        validate_attack(
            1,
            {
                "hypothesis": "flip",
                "transform": "def transform(data):return [data[0][::-1],data[1]]",
            },
        )


class CreditTests(unittest.TestCase):
    def test_delayed_reward_with_ineligible_ancestor(self):
        failed = {"exact": False}
        success = {"exact": True, "gain": 1.2, "parent_gain": 1.5}
        rows = [
            {
                "generation": g,
                "proposal": {"reuse": 1 if g == 3 else 0},
                "dev": failed,
                "challenge": failed,
            }
            for g in range(1, 4)
        ]
        rows[2]["dev"] = success
        self.assertEqual(rewards(rows), ({}, []))
        rows[2]["challenge"] = dict(success, parent_gain=1.1)
        self.assertEqual(rewards(rows)[0], {1: 0.085})
        rows[2]["proposal"]["reuse"] = 3
        with self.assertRaises(ValueError):
            rewards(rows)

    def test_review_protocol(self):
        rating = {"N": 60, "F": 65, "why": "overhead", "valid": True}
        validate_sheet({"A": rating, "B": rating}, "AB", audit=True)
        for fault in ({"valid": 1}, {"N": True}, {"F": float("nan")}, {"why": " "}):
            with self.assertRaises(ValueError):
                validate_sheet(
                    {"A": dict(rating, **fault), "B": rating}, "AB", audit=True
                )


class ArchivedComparison(unittest.TestCase):
    def test_results_recompute_without_models(self):
        from statistics import mean

        from bd_dual import read
        from pathlib import Path
        RECORDS = Path(__file__).parent

        result = read(RECORDS / "evolve_trial.json")
        for method, summary in result["summary"].items():
            group = [r for r in result["rows"] if r["method"] == method]
            self.assertEqual(len(group), 20)
            for k in ("N", "F"):
                self.assertEqual(mean(r[k] for r in group), summary[k])
            for k in ("exact", "robust", "qualified"):
                self.assertEqual(sum(r[k] for r in group), summary[k])
            for r in group:
                self.assertEqual(len(r["reviews"]), 2)
                for k in ("N", "F"):
                    self.assertEqual(mean(v[k] for v in r["reviews"]), r[k])
        for i in range(2):
            line = [r for r in result["rows"] if r["line"] == i]
            h = []
            for g in range(1, 11):
                pair = [r for r in line if r["generation"] == g]
                self.assertEqual(len(pair), 2)
                self.assertEqual(
                    pair[0]["proposal"]["contract"], pair[1]["proposal"]["contract"]
                )
                h.append(next(x for x in pair if x["method"] == "Braindance"))
                if g % 3 == 0:
                    self.assertNotEqual(
                        h[-1]["proposal"]["contract"], h[-2]["proposal"]["contract"]
                    )
            totals, events = rewards(h)
            self.assertEqual(
                {str(k): v for k, v in totals.items()}, result["credit"][i]["totals"]
            )
            for event in result["credit"][i]["events"]:
                self.assertIn(
                    {k: v for k, v in event.items() if k != "confirmed"}, events
                )
