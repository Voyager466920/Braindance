import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

import bd_qd as qd
from tests import RECORDS

HERE = RECORDS


def row(uid, fitness, origin=None, qualified=False):
    return {
        "id": uid,
        "fitness": fitness,
        "qualified": qualified,
        "origin": origin,
        "review": {"N": 70},
        "dev": {"variable": True, "n": 24, "agreements": 24},
        "proposal": {"code": f"return {uid!r}"},
    }


def batch(cells, known, gen, rows, labels):
    groups = {
        r["id"]: {"niche": k, "description": k}
        for r, k in zip(rows, labels, strict=True)
    }
    qd.merge(cells, rows, groups, gen, known)


class Diversity(unittest.TestCase):
    def test_previous_ten_with_manual_labels(self):
        rows = qd.read(HERE / "open_trial.json")["archive"]
        for r in rows:
            r["origin"] = None
        cells = {}
        batch(cells, set(), 1, rows, ["new" + s for s in "1213445647"])
        self.assertEqual(len(cells), 7)
        self.assertEqual(cells["c1-1"]["elite"]["id"], "g3")
        self.assertEqual(cells["c1-4"]["elite"]["id"], "g9")

    def test_local_competition(self):
        cells, known = {}, set()
        batch(cells, known, 1, [row("a", 45), row("b", 80)], ["new1", "new2"])
        a, b = cells["c1-1"], cells["c1-2"]
        rows = [row("c", 99, "c1-1"), row("d", 62, "c1-2", True), row("e", 95)]
        batch(cells, known, 2, rows, ["c1-2", "c1-2", "c1-1"])
        self.assertEqual(
            [r["decision"] for r in rows], ["collision", "improved", "collision"]
        )
        self.assertEqual([r["id"] for r in a["memory"]], ["a", "c"])
        self.assertEqual([r["id"] for r in b["memory"]], ["b", "d"])
        batch(
            cells,
            known,
            3,
            [row("f", 99, "c1-2"), row("g", 46, "c1-1")],
            ["c1-2", "c1-1"],
        )
        self.assertEqual(b["elite"]["id"], "d")
        self.assertEqual(a["elite"]["id"], "g")

    def test_rotation_and_duplicates(self):
        cells, known = {}, set()
        rows = [row("a", 90), row("b", 10), row("a2", 60), row("x", 98)]
        rows[2]["proposal"] = rows[0]["proposal"]
        rows[3]["dev"] = {"error": "timeout"}
        batch(cells, known, 1, rows, ["new1", "new2", "new3", "new4"])
        self.assertEqual(len(cells), 2)
        self.assertEqual(qd.schedule(cells, 2, 1), ["c1-1", None])
        batch(cells, known, 2, [row("c", 50, "c1-1")], ["c1-1"])
        self.assertEqual(qd.schedule(cells, 2, 1), ["c1-2", None])
        self.assertEqual(cells["c1-1"]["elite"]["id"], "a")

    def test_exchange(self):
        trial = qd.read(HERE / "qd_trial.json")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = SimpleNamespace(
                run=root,
                task=root / "topic",
                papers=root / "papers.json",
                width=3,
                jobs=3,
                scouts=1,
                rounds=2,
                engine="local",
                panel=1,
                prior_art=False,
                backend="codex",
                exchange=True,
            )
            a.task.write_text(trial["task"])
            qd.save(a.papers, trial["papers"])
            ref = root / "ref"
            ref.write_text("offline replay")
            barrier = Barrier(3, timeout=15)
            original = qd.candidate

            def together(*args):
                barrier.wait()
                return original(*args)

            with (
                patch.object(qd.bd_aris, "catalog", return_value={"idea-creator": ref}),
                patch.object(qd.bd_aris, "verify"),
                patch.object(qd, "candidate", together),
            ):
                with self.assertRaises(SystemExit) as e:
                    qd.evolve(a)
                self.assertEqual(e.exception.code, 2)
                self.assertFalse((root / "archive.json").exists())
                for gen in (1, 2, 3):
                    folder = root / f"r{gen}"
                    folder.mkdir(exist_ok=True)
                    for key in (
                        "niches",
                        *[
                            f"s{i}/idea-{role}"
                            for i in (1, 2, 3)
                            for role in ("author", "judge")
                        ],
                    ):
                        path = folder / (key + ".json")
                        path.parent.mkdir(exist_ok=True)
                        qd.save(path, trial["responses"][str(path.relative_to(root))])
                a.rounds = 1
                qd.evolve(a)
                a.rounds = 3
                qd.evolve(a)
                state = qd.read(root / "archive.json")
                self.assertEqual(state["metrics"], trial["metrics"])
                for r in state["history"]:
                    self.assertEqual(
                        [r[key] for key in ("agent", "parent", "niche", "decision")],
                        trial["expected"][r["id"]],
                    )
                self.assertEqual(qd.read(root / "shortlist.json"), trial["shortlist"])
                ancestry = set()
                for item in state["history"]:
                    folder = root / item["id"]
                    prompt = qd.read(folder / "idea-author.request.json")["prompt"]
                    context = json.loads(
                        prompt.split(qd.CONTRACT, 1)[1].split("\nARIS reference:", 1)[0]
                    )
                    if item["parent"]:
                        ancestry.add(item["origin"])
                        self.assertEqual(context["ancestor"]["id"], item["parent"])
                        self.assertNotEqual(context["ancestor"]["agent"], item["agent"])
                        self.assertEqual(context["avoid"], [])
                        self.assertEqual(
                            context["local_feedback"][-1], context["ancestor"]["review"]
                        )
                    else:
                        self.assertIsNone(context["ancestor"])
                        self.assertFalse(context["local_feedback"])
                self.assertGreaterEqual(len(ancestry), 2)
                a.width = 4
                with self.assertRaisesRegex(ValueError, "settings changed"):
                    qd.evolve(a)
