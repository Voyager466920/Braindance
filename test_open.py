import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import bd_aris
import bd_match
import bd_open as engine


class OpenTest(unittest.TestCase):
    def test_restricted(self):
        for body in [
            "import os",
            "return open('anything')",
            "return x.__class__",
            "return sum([1])",
            "return [[0],[0],-1,1]",
        ]:
            run = engine.execute({"code": "def sample(x):\n    " + body}, [1, 2])
            self.assertIn("error", run["summary"])

    def test_eligibility(self):
        valid = dict.fromkeys("NSFV", 70)
        measure = engine.summarize([[[1], [1], 10, 9], [[2], [2], 5, 3]], 2)
        self.assertTrue(engine.select(valid, measure)[1])
        for k in "NSFV":
            self.assertFalse(engine.select({**valid, k: 59}, measure)[1])
        for bad in [
            dict(measure, variable=False),
            dict(measure, agreements=1),
            dict(measure, wins=1),
            {"error": "failed"},
        ]:
            self.assertFalse(engine.select(valid, bad)[1])
        self.assertGreater(
            engine.select(dict(valid, N=85), measure)[0],
            engine.select(dict(valid, F=85), measure)[0],
        )

    def test_runtime(self):
        self.assertTrue(set(engine.seeds("dev")).isdisjoint(engine.seeds("test")))
        trial = engine.execute(
            {"code": "def sample(x):\n    return [[x],[x+sin(0)],x+1,x]"},
            engine.seeds("test"),
        )
        self.assertTrue(engine.sound(trial["summary"]))

    def test_evidence_gate(self):
        r = {**dict.fromkeys("NSFV", 85), "critique": "uncited", "strategy": "check"}
        args = Namespace(panel=1, prior_art=True, exchange=True)
        with (
            patch.object(engine, "ask", return_value=r),
            patch.object(engine, "evidence_search", return_value=[]),
        ):
            self.assertLess(
                engine.review(Path("."), "g", "test", {}, {}, [], args)["N"], 60
            )

    @unittest.skipUnless(bd_aris.home().exists(), "Install ARIS first")
    def test_replay(self):
        record = engine.read(Path(__file__).with_name("open_trial.json"))
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("bd_dual.invoke", side_effect=AssertionError),
        ):
            folder = Path(tmp) / "replay"
            bd_match.restore(folder, record)
            args = Namespace(
                task=folder / "task.txt",
                papers=folder / "papers.json",
                run=folder / "train",
                engine="local",
                backend="codex",
                exchange=True,
                panel=1,
                generations=10,
            )
            engine.evolve(args)
            rows = engine.read(folder / "train/archive.json")
            self.assertEqual(
                [x["agent"] for x in rows], [x["agent"] for x in record["archive"]]
            )
            data = bd_match.compare(folder, record["control"])
            table = bd_match.analyze(folder, data, record["reviews"])
            self.assertEqual(table, record["results"])
            self.assertEqual(len({v["proposal"]["code"] for v in data.values()}), 20)


def ablation(source):
    """G9 post hoc matched control. Enumerate a full period of the toy input map."""
    condition = "zip(x,cap)):"
    if source.count(condition) != 1:
        raise ValueError("Unexpected experiment")
    alt = (
        source.replace(condition, "zip(x,[4]*k)):")
        .split("def sample(")[0]
        .replace("def run(", "def conservative(")
    )
    combined = (
        source.split("def sample(")[0]
        + "\n"
        + alt
        + """
def sample(seed):
    a,m=run(seed,False)
    b,n=conservative(seed,True)
    c,p=run(seed,True)
    return [a+a,b+c,n,p]
"""
    )
    rows = []
    for first in range(1, 3056, 256):
        trial = engine.execute(
            {"code": combined}, list(range(first, min(first + 256, 3056)))
        )
        rows.extend(trial["raw"])
    summary = engine.summarize(rows, 3055)
    summary["net_saved_fraction"] = 1 - sum(r[3] for r in rows) / sum(
        r[2] for r in rows
    )
    return summary


if __name__ == "__main__":
    from pathlib import Path

    print(
        ablation(
            engine.read(Path(__file__).with_name("open_trial.json"))["archive"][8][
                "proposal"
            ]["code"]
        )
    )
