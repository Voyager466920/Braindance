"""Regression checks for role separation, contract enforcement and charged prefix work."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from braindance_research import council as c


def proposal(role, g=1, ok=True):
    return dict(
        role=role,
        generation=g,
        proposal=dict(title=role),
        signature=role,
        ok=ok,
        N=70,
        F=80,
        calls=8,
        surprise=10,
        distance=60,
        rejected=[],
    )


class CouncilTest(unittest.TestCase):
    def test_host_counts_wasted_work_and_prefix(self):
        x = c.control(10)
        m = c.measure(x, c.cases(0, "dev"))
        self.assertEqual(m["calls"], 10)
        self.assertAlmostEqual(m["mae"], 0, places=12)
        x["code"] = x["code"].replace("return []", "return flow(z,0,p)")
        m = c.measure(x, c.cases(0, "dev"))
        self.assertEqual((m["pre"], m["post"], m["calls"]), (1, 10, 11))
        self.assertFalse(m["ok"])

    def test_unavailable_intent_and_limits(self):
        for expr in [
            "return g",
            "return [flow(z,0,p) for i in range(6)]",
            "return open('secrets')",
        ]:
            x = c.control(6)
            x["code"] = x["code"].replace("return []", expr)
            m = c.measure(x, c.cases(1, "dev"))
            self.assertIn("error", m)
            self.assertFalse(m["ok"])

    def test_matched_cases(self):
        for i in (0, 1):
            batch = c.cases(i, "test")
            self.assertEqual(len(batch), 96)
            self.assertNotEqual(batch[:32], c.cases(i, "dev"))
            for raw, masked in zip(batch, c.ablation(batch)):
                self.assertEqual(raw[1:], masked[1:])
                self.assertEqual(masked[0], [0.0, 0.0, 0.0])

    def test_policy_execution_and_validation(self):
        policy = """def sample(h):
    a=len(h)-1
    return [a,-1,'break' if not h else 'transfer','Adapt']"""
        self.assertEqual(c.plan(policy, [])[0], -1)
        self.assertEqual(c.plan(policy, [{}])[:3], [0, -1, "transfer"])
        for bad in [
            "[3,-1,'transfer','a']",
            "[-1,-1,'rewrite_contract','a']",
            "open('input')",
        ]:
            with self.assertRaises(ValueError):
                c.plan("def sample(h):\n    return " + bad, [])

    def test_archived_strategy_recovery(self):
        h = [dict(trials=[proposal(k, g, g == 1) for k in c.ROLES]) for g in (1, 2, 3)]
        self.assertEqual(c.strategy_parent("engineer", h), 1)
        h[2]["trials"][1]["ok"] = True
        self.assertEqual(c.strategy_parent("engineer", h), 3)

    def test_archive_never_includes_other_arms_or_offtopic(self):
        ts = [proposal(k) for k in c.ARMS]
        ts[0].update(rejected=["npu"], N=100, ok=False)
        row = dict(trials=ts, legacy=None)
        self.assertEqual([x["role"] for x in c.archive([row])], list(c.ROLES[1:]))
        self.assertNotEqual(c.representatives(row)["v0.15"], "explorer")
        self.assertIsNone(c.representatives(row)["v0.14"])
        self.assertEqual(len(c.select_seats(ts)), 2)
        for t in ts:
            t["rejected"] = ["prefix"]
        self.assertEqual(c.select_seats(ts), {})
        self.assertIsNone(c.representatives(row)["v0.15"])

    def test_review_and_cache(self):
        policy = dict(requirements={"quality": "a"}, counterfactuals={"input": "b"})
        r = dict(N=71, F=52, failed=["nonexistent"], valid=True, why="test")
        with self.assertRaises(ValueError):
            c.check_sheet({"A": r}, {"A": "legacy"}, policy)
        with TemporaryDirectory() as root:
            d = Path(root)
            c.save(d / "round.json", dict(policy="other", parent=None))
            with self.assertRaises(ValueError):
                c.load_round(d, dict(policy=policy), [])
