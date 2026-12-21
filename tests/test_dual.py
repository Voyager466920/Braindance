import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import bd_aris as aris
import bd_dual as dual
from tests import RECORDS


class DualTests(unittest.TestCase):
    def test_gate(self):
        r = {
            "N": 70,
            "C": 61,
            "S": 8,
            "F": 20,
            "D": 60,
            "matches": [],
            "critique": "test",
        }

        def gate(**changes):
            return dual.route(dual.score([{**r, **changes}], {"old", "live"}), {"live"})

        self.assertEqual(gate(), "qualify")
        self.assertEqual(gate(S=3), "repair")
        self.assertEqual(gate(D=59), "reject")
        self.assertEqual(gate(matches=["old"]), "reject")
        self.assertEqual(gate(matches=["live", "old"]), "reject")
        self.assertEqual(gate(matches=["live"], D=0), "qualify")
        self.assertEqual(gate(N=59), "repair")
        with self.assertRaises(ValueError):
            gate(S=10)
        severe = dual.score([{**r, "S": 3}] * 3 + [r] * 2, set())
        self.assertEqual(dual.route(severe, {}), "reject")

    def test_bad_download(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(aris, "home", return_value=Path(tmp) / "tree"),
        ):
            data = Path(tmp) / "wrong"
            data.write_text("bad")
            with self.assertRaisesRegex(ValueError, "checksum"):
                aris.install(data)
            self.assertFalse(aris.home().exists())

    @unittest.skipUnless(
        aris.home().is_dir(), "Install ARIS to run the integration tests"
    )
    def test_all_routes(self):
        for b in ["claude", "codex"]:
            files = aris.catalog(aris.verify(aris.home()), b)
            self.assertEqual(len(files), 88)
            for name in files:
                self.assertIn(name, aris.launch(aris.home(), b, name, "input")[-1])

    @unittest.skipUnless(aris.home().is_dir(), "Run braindance aris install first")
    def test_pilot_replay(self):
        data = json.loads((RECORDS / "trial.json").read_text())
        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(dual, "invoke", side_effect=AssertionError),
        ):
            d = Path(td)
            for name, value in data["responses"].items():
                dual.save(d / name, value)
            dual.save(d / "papers.json", data["papers"])
            (d / "task").write_text(data["task"])
            args = Namespace(
                run=d,
                task=d / "task",
                papers=d / "papers.json",
                query=None,
                panel=1,
                capacity=12,
                backend="codex",
                exchange=True,
                engine="local",
                generations=3,
            )
            dual.run(args)
            self.assertEqual(
                dual.digest(dual.read(d / "archive.json")), data["archive_digest"]
            )
            self.assertEqual(
                dual.read(d / "champion.json"), dual.read(d / "g1" / "bundle.json")
            )
            self.assertEqual(len(dual.read(d / "archive.json")["active"]), 3)
            (d / "task").write_text("different")
            with self.assertRaises(ValueError):
                dual.run(args)
