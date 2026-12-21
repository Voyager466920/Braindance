"""Compatibility checks for pre-refactor imports and stored experiments."""

import hashlib
import json
import unittest
from importlib import import_module
from pathlib import Path

from braindance_research.common import storage


class CompatibilityTests(unittest.TestCase):
    def test_public_modules_alias_implementations(self):
        aliases = Path(__file__).resolve().parents[1] / "src" / "compat"
        for path in aliases.glob("*.py"):
            with self.subTest(module=path.stem):
                module = import_module(path.stem)
                self.assertTrue(module.__name__.startswith("braindance_research."))
                self.assertIs(module, import_module(module.__name__))

    def test_previous_json_format_and_hash(self):
        import bd_dual
        import bd_runtime

        data = {"한글": [3.5, None], "a": {"b": True}}
        encoded = json.dumps(data, ensure_ascii=False, sort_keys=True)
        self.assertEqual(bd_dual.encode(data), encoded)
        self.assertEqual(bd_runtime.digest(data), hashlib.sha256(encoded.encode()).hexdigest())
        self.assertIs(bd_dual.read, storage.read)
        self.assertIs(bd_runtime.save, storage.save)
