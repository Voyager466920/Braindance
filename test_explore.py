import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from braindance_research import explore as e


def candidate():
    result = dict.fromkeys(
        "title problem mechanism contract nearest delta experiment metric failure".split(),
        "case",
    )
    return dict(
        **result,
        threshold=0,
        reuse=0,
        code="""def sample(seed, enabled, inherited):
    return [seed%5+(not enabled)+2*(not inherited),seed]""",
    )


class TestExplore(unittest.TestCase):
    def test_no_parent_context(self):
        independent = e.prompt("task", [], "skill")
        self.assertNotIn("SECRET", independent)
        self.assertIn('"context": null', independent)
        self.assertIn("SECRET", e.prompt("task", [], "skill", {"parent": "SECRET"}))

    def test_intervention(self):
        x = candidate()
        m = e.measure(x, [1, 2, 3])
        self.assertEqual((m["delta"], m["legacy"], m["wins"]), (1, 2, 3))
        x["threshold"] = 1
        self.assertFalse(e.measure(x, [1, 2])["passed"])
        self.assertTrue(set(e.split(0, 1, "dev")).isdisjoint(e.split(0, 1, "test")))

    def test_invalid_metrics(self):
        for value in (
            "[0,1]",
            "[0, seed+enabled]",
            "[float('nan'),seed]",
            "[True,seed]",
            "open('file')",
        ):
            x = dict(
                candidate(),
                code="def sample(seed,enabled,inherited):\n    return " + value,
            )
            self.assertIn("error", e.measure(x, [1, 2]))

    def test_audit_before_novelty_and_replay(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "g1"
            d.mkdir()
            (root / "g0").mkdir()
            e.save(root / "g0/row.json", {})
            pair = {"child": candidate(), "scout": dict(candidate(), title="new")}
            # Generation one shuffles the independent proposal to A.
            report = dict(
                N=90, F=50, why="circular test", valid=False, seeds=list(range(1, 9))
            )
            e.save(d / "audit.json", {"A": report, "B": dict(report, N=44, valid=True)})
            a = SimpleNamespace(exchange=True, recheck=True)
            row = e.select(a, d, 0, 1, pair, "agent")
            self.assertEqual(row["winner"], "child")
            row["dev"]["delta"] = 9
            e.save(d / "row.json", row)
            with self.assertRaisesRegex(ValueError, "drift"):
                e.select(a, d, 0, 1, pair, "agent")
