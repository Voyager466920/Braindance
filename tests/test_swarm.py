import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

import bd_benchmark as bench
import bd_swarm as sw
from tests import RECORDS


def result(plan, *, both=True):
    uid = plan["id"]
    return {
        "id": uid,
        "origin": plan["origin"],
        "parent": plan["parent"] and plan["parent"]["id"],
        "donor": plan["donor"] and plan["donor"]["id"],
        "mode": plan["mode"],
        "depth": 1,
        "fitness": 55,
        "qualified": False,
        "proposal": {"code": uid, "title": uid, "mechanism": uid},
        "dev": {"n": 24, "agreements": 24, "variable": True},
        "review": {"N": 50},
        "audit": {
            "niche": "new1",
            "description": uid,
            "both": both,
            "overlap": "x",
            "delta": "x",
            "url": "",
        },
    }


def empty():
    return {
        "history": [],
        "metrics": [],
        "cells": {},
        "pending": {},
        "counts": {"l1": 0, "l2": 0},
    }


def advance(state, lane):
    plan = sw.schedule(state, lane)
    state["pending"][lane] = plan
    sw.commit(state, lane, result(plan))


class Teams(unittest.TestCase):
    def test_splice(self):
        dev = sw.make()["dev"]
        errors = sw.evaluate(sw.seed(), dev)[1]
        a, b = [sw.change(sw.seed(), errors, i, "local") for i in [1, 2]]
        merged, role = sw.splice(a, b)
        self.assertIsNotNone(role)
        self.assertNotIn(role, a["skills"])
        self.assertEqual(merged["skills"][role], b["skills"][role])
        self.assertIn(role, merged["graph"][-1]["inputs"])
        self.assertIn("# begin " + role, merged["source"])
        self.assertTrue(sw.evaluate(merged, dev)[0]["mrr"] >= 0)
        self.assertIsNone(sw.splice(a, a)[1])

    def test_parallel_no_barrier(self):
        event = Event()

        def worker(a, cfg, ref, plan):
            if plan["id"] == "l2/g1":
                self.assertTrue(event.wait(8))
            if plan["id"] == "l1/g2":
                event.set()
            return result(plan)

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = SimpleNamespace(
                run=root,
                task=root / "task",
                papers=root / "docs",
                engine="local",
                panel=1,
                jobs=2,
                focus=0,
                rounds=2,
                prior_art=False,
                exchange=False,
                backend="codex",
            )
            a.task.write_text("study")
            sw.save(a.papers, [{}])
            refs = {k: a.task for k in ["idea-creator", "novelty-check"]}
            with (
                patch.object(sw.bd_aris, "catalog", return_value=refs),
                patch.object(sw.bd_aris, "verify"),
                patch.object(sw, "worker", worker),
                patch.object(sw, "reconcile"),
                patch.object(sw, "report"),
            ):
                sw.evolve(a)
                state = sw.read(root / "archive.json")
                self.assertEqual(state["counts"], {"l1": 2, "l2": 2})
                self.assertFalse(state["pending"])
                self.assertEqual(len(state["history"]), 4)
                with patch.object(sw, "worker", side_effect=AssertionError):
                    sw.evolve(a)
                a.focus = 1
                with self.assertRaisesRegex(ValueError, "Changed settings"):
                    sw.evolve(a)

    def test_diversity_and_rejected_cross(self):
        state = empty()
        for lane in ("l1", "l2", "l1"):
            advance(state, lane)
        self.assertEqual(sw.schedule(state, "l1")["mode"], "explore")
        self.assertIsNotNone(sw.schedule(state, "l1", 1)["parent"])
        advance(state, "l2")
        plan = sw.schedule(state, "l1")
        self.assertEqual(plan["mode"], "cross")
        self.assertNotEqual(plan["parent"]["id"], plan["donor"]["id"])
        state["pending"]["l1"] = plan
        self.assertNotEqual(sw.schedule(state, "l2")["origin"], plan["origin"])
        row = result(plan, both=False)
        sw.commit(state, "l1", row)
        self.assertEqual(row["decision"], "failed-cross")
        self.assertNotEqual(row["id"], state["cells"][row["origin"]]["elite"]["id"])

    def test_stale_discovery(self):
        state = empty()
        plan = sw.schedule(state, "l2")
        state["pending"]["l2"] = plan
        advance(state, "l1")
        row = result(plan)
        with (
            TemporaryDirectory() as tmp,
            patch.object(sw, "classify", return_value={row["id"]: {"niche": "c1-1"}}),
        ):
            sw.reconcile(Path(tmp), state, "l2", row, True)
        sw.commit(state, "l2", row)
        self.assertEqual(row["decision"], "collision")
        self.assertEqual(len(state["cells"]), 1)

    def test_tampered_parent(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            sw.snapshot(root / "agent", sw.seed())
            with self.assertRaisesRegex(ValueError, "Modified parent"):
                sw.load_agent(root, {"id": ".", "agent": "invalid"})

    def test_matched_budget(self):
        paths = bench.inputs(Path("."), 10)
        self.assertEqual(len({p for pair in paths for p in pair}), 6)
        self.assertEqual(str(paths[0][-1]), "aris/20.json")

    def test_memory(self):
        here = RECORDS
        pool = sw.prior_runs([here / "open_trial.json", here / "qd_trial.json"])
        self.assertEqual(len(pool), 29)
        with (
            patch.object(sw, "ask", return_value={"match": "unknown", "why": "text"}),
            self.assertRaises(ValueError),
        ):
            sw.archive_check(None, {}, pool, False)

    def test_replay_paths(self):
        with self.assertRaises(ValueError):
            bench.replay({"rows": {str(i): {"file": "../escape"} for i in range(6)}})
