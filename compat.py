"""Preserve old import identities, monkeypatches and python -m entry points."""

import sys
from importlib import import_module
from runpy import run_module


def expose(name, target):
    if name == "__main__":
        run_module(target, run_name="__main__")
    else:
        sys.modules[name] = import_module(target)
