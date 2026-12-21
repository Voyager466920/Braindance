"""Shared timing protocol for paired and four-way isolated trials."""

import random
import subprocess
from statistics import median

from braindance_research.agents.bd_dgm import isolated
from braindance_research.agents.bd_seed import seed


def seeds_for(split):
    if split == "stress":
        return list(range(24, 72))
    development = split in {"dev", "probe-dev"}
    return random.Random(132947 if development else 9851241).sample(
        range(1, 10**8), 24 if development else 48
    )


def summarize(raw, ablation):
    columns = range(1, 5) if ablation else range(1, 3)
    times = [[median(case[j]) for case in raw] for j in columns]
    ref, child = times[:2]

    def ratio(column):
        return round(median(x / y for x, y in zip(column, child)), 4)

    tail = [sorted(t)[(95 * len(t) - 1) // 100] for t in times]
    if ablation:
        return {
            "exact": True,
            "speedup": ratio(ref),
            "gain": ratio(times[2]),
            "parent_gain": ratio(times[3]),
            "p95_ns": tail,
            "wins": sum(x > y for x, y in zip(times[2], child)),
        }
    return {
        "n": len(raw),
        "exact": True,
        "ref_ns": median(ref),
        "candidate_ns": median(child),
        "p95_ns": tail,
        "speedup": ratio(ref),
        "wins": sum(x > y for x, y in zip(ref, child)),
    }


def benchmark(oracle, code, split, *, previous=None):
    seeds = seeds_for(split)
    agent = seed()
    agent["source"] = code
    ablation = previous is not None
    try:
        raw = isolated(
            agent,
            op="ablate" if ablation else "paired",
            oracle=oracle,
            seeds=seeds,
            previous=previous,
        )
        if len(raw) != len(seeds):
            raise ValueError("Incomplete run")
        if not ablation and len({tuple(case[0]) for case in raw}) < 2:
            raise ValueError("No variation")
        return {"raw": raw, "summary": summarize(raw, ablation)}
    except (ValueError, TypeError, ArithmeticError, subprocess.TimeoutExpired) as error:
        return {
            "raw": [],
            "summary": {
                "exact": False,
                "error": str(error)[: 200 if ablation else 180],
            },
        }
