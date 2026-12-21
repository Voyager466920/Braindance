"""Keep proposals and judge responses fixed while varying only Scholar availability."""

import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from braindance_research import app
from braindance_research.common.bd_runtime import Session
from braindance_research.common.storage import read
from braindance_research.integrations import bd_papers


class LiteratureSelectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rows = [
            dict(title=f"Source {i}", abstract=f"Verified quotation number {i}.",
                 date="2026", url=f"https://example.org/{i}")
            for i in (1, 2)
        ]
        self.stages = []

    def answer(self, stage, prompt, timeout):
        self.stages.append(stage)
        return {
            "landscape": dict(queries=["system"]),
            "deep-research": dict(queries=["control"], map=[]),
            "ideate": dict(claim="fixed", mechanism="m", falsifier="f", query="step"),
            "countersearch": dict(query="confound"),
            "novelty": dict(
                status="plausible", risks="",
                comparisons=[dict(id=f"P{i}", quote=p["abstract"])
                             for i, p in enumerate(self.rows, 1)],
            ),
            "challenge": dict(objection="unmatched input delay"),
            "judge": dict(evidence=4, feasibility=4, falsifiability=4, weakness="w"),
            "validate": dict(state="untested"),
            "evolve": dict(field="plan", value="use matched controls"),
        }.get(stage, {"plan": "paired test"})

    def trial(self, name, limited, total=2):
        def arxiv(q, timeout):
            return self.rows

        def scholar(q, timeout):
            if limited:
                raise HTTPError("url", 429, "busy", {"Retry-After": "300"}, None)
            return self.rows  # Duplicate records keep the judge packet identical.

        root = self.root / name
        with (
            patch.dict(os.environ, {"BD_EXCHANGE": ""}),
            patch.object(bd_papers, "arxiv", arxiv),
            patch.object(bd_papers, "scholar", scholar),
            patch.object(bd_papers.time, "sleep"),
            patch("braindance_research.common.bd_runtime.invoke", self.answer),
        ):
            session = Session(root, 100, 1)
            brief = session.s["brief"] = dict(topic="VLA", fixed_idea="")
            app.evolve(session, brief, None, {}, total, 1, 17)
        return read(root / "state.json")

    def test_two_generations_only_availability_changes(self):
        normal = self.trial("normal", False)
        limited = self.trial("limited", True)
        for key in ("idea", "judge", "attack", "packet_hash", "papers"):
            self.assertEqual([n[key] for n in normal["archive"]],
                             [n[key] for n in limited["archive"]])
        for state in (normal, limited):
            self.assertEqual([n["generation"] for n in state["archive"]], [0, 1])
        self.assertEqual(normal["archive"][1]["parent"], 0)
        self.assertTrue((self.root / "normal/champion.json").is_file())
        self.assertEqual(limited["phase"], "exploration")
        self.assertEqual(limited["pending_literature"], [0, 1])
        for n in limited["archive"]:
            self.assertEqual(n["novelty"]["status"], "unknown")
            self.assertIsNone(n["parent"])
            self.assertIsNone(n["patch"])
            self.assertEqual(n["attack"]["objection"], "unmatched input delay")
        self.assertFalse((self.root / "limited/champion.json").exists())
        self.assertIn("Phase: exploration", (self.root / "limited/morning.md").read_text())

    def test_resume_after_cooldown_without_regenerating(self):
        root = self.root / "resume"
        with patch.object(bd_papers.time, "time", return_value=1000):
            before = self.trial("resume", True)
            (root / "champion.json").write_text("{}")  # legacy stale selection
            self.stages.clear()
            self.trial("resume", True)
            self.assertFalse((root / "champion.json").exists())
            self.assertEqual(self.stages, [])
        with patch.object(bd_papers.time, "time", return_value=1301):
            after = self.trial("resume", False)
        self.assertEqual(self.stages, ["novelty", "novelty"])
        self.assertEqual(after["phase"], "evolution")
        self.assertEqual(after["pending_literature"], [])
        self.assertTrue((root / "champion.json").exists())
        for old, new in zip(before["archive"], after["archive"], strict=True):
            for field in ("id", "idea", "attack", "plan", "parent"):
                self.assertEqual(old[field], new[field])
            self.assertEqual(new["review_history"][0]["novelty"], old["novelty"])
            self.assertEqual(new["novelty"]["status"], "plausible")
            self.assertEqual(new["score"], 12)
        self.assertIn(self.trial("resume", False, 3)["archive"][2]["parent"], [0, 1])

    def test_unknown_cannot_beat_lower_scoring_verified_parent(self):
        state = self.trial("mixed", False)
        low, high = state["archive"]
        low["score"] = 2
        high["score"] = 4
        high["novelty"]["status"] = "unknown"
        session = Session(self.root / "mixed", 100, 1)
        session.s = state
        app.report(session)
        self.assertEqual(read(session.root / "champion.json"), low["policy"])
        self.assertIs(app.select([high, low], random.Random(17)), low)
        self.assertIsNone(app.select([high], random.Random(17)))
