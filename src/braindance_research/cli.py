"""Paired, resumable open-contract research and external falsification."""

import argparse
import fcntl
from pathlib import Path


from .engine import load_generation, step
from .review import finish

from braindance_research.common import options
from braindance_research.common.storage import digest, read, save
from braindance_research.integrations import bd_aris
from braindance_research.search.bd_depth import ROOTS, folder, founder


def main():
    p = argparse.ArgumentParser(prog="braindance evolve")
    for name in ("task", "papers", "run"):
        p.add_argument("--" + name, required=True, type=Path)
    options.rounds(p)
    options.exchange(p)
    a = p.parse_args()
    if a.rounds < 1:
        p.error("Positive rounds required")
    a.engine = "local"
    a.run.mkdir(parents=True, exist_ok=True)
    skills = bd_aris.catalog(bd_aris.verify(bd_aris.home()), "codex")
    ref = skills["idea-creator"].read_text()
    cfg = dict(
        task=a.task.read_text(),
        papers=read(a.papers),
        rounds=a.rounds,
        skill=digest(ref),
    )
    with (a.run / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = a.run / "config.json"
        if path.exists() and read(path) != cfg:
            raise ValueError("Changed configuration")
        save(path, cfg)
        rows = []
        pending = False
        for i, root in enumerate(ROOTS):
            founder(a, "", i, root)
            h = []
            for g in range(1, a.rounds + 1):
                d = folder(a, "", i, g)
                try:
                    r = (
                        load_generation(
                            d,
                            i,
                            g,
                            h[-1] if h else read(folder(a, "", i, 0) / "row.json"),
                        )
                        if (d / "row.json").exists()
                        else step(a, cfg, ref, i, g, h)
                    )
                except SystemExit as e:
                    if e.code != 2:
                        raise
                    pending = True
                    break
                h.append(r)
            rows.append(h)
        if pending:
            raise SystemExit(2)
        finish(a, rows, skills)
