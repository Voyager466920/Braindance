import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bd_dgm as d


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux worker required")
class TestDGM(unittest.TestCase):
    def test_cli_preserves_first_option(self):
        cli = Path(__file__).resolve().parents[1] / "src" / "braindance.py"
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run(
                [sys.executable, str(cli), "dgm", "--run", "lab",
                 "--generations", "1", "--width", "1"],
                cwd=work,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((Path(work) / "runs" / "lab" / "champion.json").is_file())

    def test_lineage(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            state, result = d.run(root, 2, 2, 17, "local", d.DATA)
            self.assertEqual(len(state["nodes"]), 5)
            self.assertEqual(state["rejected"], [])
            for n in state["nodes"][1:]:
                parent = state["nodes"][n["parent"]]
                self.assertLess(parent["generation"], n["generation"])
                diff = (root / str(n["id"]) / "changes.diff").read_text()
                for key in ("source", "skills", "graph"):
                    self.assertIn("child/" + key, diff)
            self.assertEqual(d.run(root, 2, 2, 17, "local", d.DATA)[1], result)
            self.assertTrue(
                any(
                    set(state["nodes"][n["parent"]]["roles"]) - set(n["roles"])
                    for n in state["nodes"][1:]
                )
            )
            (root / "0" / "bundle.json").write_text("{}")
            with self.assertRaises(ValueError):
                d.run(root, 3, 2, 17, "local", d.DATA)

    def test_isolation(self):
        for statement in [
            "open('/etc/passwd')",
            "import os",
            "x = (1).__class__",
            "print(3)",
        ]:
            a = d.seed()
            a["source"] += statement + "\n"
            with self.assertRaises(ValueError):
                d.isolated(a, op="rank", cases=[])

    def test_seccomp(self):
        # Exercise the OS filter independently of source validation.
        for statement in ["open('/dev/null')", "socket.socket()"]:
            probe = "import socket,bd_isolate;bd_isolate.restrict();" + statement
            result = subprocess.run(
                [sys.executable, "-c", probe],
                cwd=Path(d.__file__).parent,
                capture_output=True,
            )
            import signal

            self.assertEqual(result.returncode, -signal.SIGSYS)

    def test_graph(self):
        a = d.seed()
        a["graph"][0]["inputs"] = ["editor"]
        with self.assertRaises(ValueError):
            d.check(a)
        a = d.seed()
        a["skills"]["orphan"] = {}
        with self.assertRaises(ValueError):
            d.check(a)

    def test_independent(self):
        a = d.seed()
        cases = d.make()["test"]
        with patch.object(d, "isolated", wraps=d.isolated) as launch:
            d.evaluate(a, cases)
            for row in launch.call_args.kwargs["cases"]:
                self.assertEqual(set(row), {"query", "papers"})
                self.assertTrue(
                    all(set(p) == {"title", "abstract"} for p in row["papers"])
                )

    def test_council(self):
        a = d.change(d.seed(), [], 1, "local")
        calls = []

        def ask(stage, **data):
            calls.append((stage, data))
            return {"objection": data["review_role"]}

        self.assertEqual(d.council(a, ask, {}, []), {"objection": "editor"})
        self.assertEqual(len(calls), len(a["graph"]))
        self.assertIn("survey", calls[-1][1]["prior"])

    def test_topics(self):
        with (
            tempfile.TemporaryDirectory() as name,
            patch(
                "braindance.propose",
                return_value={"score": 5, "judge": {"weakness": "w"}},
            ) as mock,
        ):
            out = d.assess_research(Path(name), d.seed(), ["one", "two"])
            self.assertEqual(mock.call_count, 2)
            self.assertNotEqual(
                mock.call_args_list[0].args[0].root, mock.call_args_list[1].args[0].root
            )
            self.assertEqual(len(out), 2)
