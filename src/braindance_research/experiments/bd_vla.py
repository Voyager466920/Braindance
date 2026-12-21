"""Trusted CPU proxy. Input JSON on stdin, no generated code execution."""

import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter_ns

SPACE = {
    "group": [1, 2, 3, 6],
    "workers": [0, 1, 2],
    "tile": [0, 64, 128, 256],
    "fused": [True, False],
    "tail": [0, 1, 2, 3],
}
SERIAL = {"group": 6, "workers": 0, "tile": 0, "fused": True, "tail": 0}
OVERLAP = {"group": 1, "workers": 1, "tile": 0, "fused": True, "tail": 0}


def validate(plan):
    if set(plan) != set(SPACE) or any(
        type(plan[k]) != type(opts[0]) or plan[k] not in opts
        for k, opts in SPACE.items()
    ):
        raise ValueError("Invalid plan")
    if not plan["workers"] and (plan["group"] != 6 or plan["tail"]):
        raise ValueError("Invalid serial schedule")


def measure(plans, tokens, count, seed):
    for p in plans.values():
        validate(p)
    for key in (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "BLIS_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ):
        os.environ[key] = "1"
    import numpy as np

    rng = np.random.default_rng(seed)

    def matrix(*shape):
        return rng.standard_normal(shape, dtype=np.float32) / np.float32(128**0.5)

    backbone = matrix(6, 2, 128, 128)
    weights = matrix(6, 2, 128, 128)
    buffers = {key: np.empty((6, 2, 128, tokens), dtype=np.float32) for key in plans}

    def execute(x, out, p, pool):
        cache = []
        futures = []
        tile = p["tile"] or tokens

        def project(start, end):
            for i in range(start, end):
                for pos in range(0, tokens, tile):
                    rows = cache[i][:, pos : pos + tile]
                    dest = out[i, :, :, pos : pos + tile]
                    if p["fused"]:
                        dest[:] = (rows @ weights[i]).transpose(0, 2, 1)
                    else:
                        for j, w in enumerate(weights[i]):
                            dest[j] = (rows[j] @ w).T

        cut = 6 - p["tail"] if pool else 0
        start = 0
        for end, w in enumerate(backbone, 1):
            x = np.tanh(x @ w)
            cache.append(x)
            if end <= cut and (end - start == p["group"] or end == cut):
                futures.append(pool.submit(project, start, end))
                start = end
        project(cut, 6)
        for f in futures:
            f.result()

    order = list(plans)
    shuffle = random.Random(seed)
    rows = {k: [] for k in plans}
    errors = {k: 0.0 for k in plans}
    with ThreadPoolExecutor(1) as one, ThreadPoolExecutor(2) as two:
        for r in range(-4, count):
            x = matrix(2, tokens, 128)
            shuffle.shuffle(order)
            for k in order:
                p = plans[k]
                pool = [None, one, two][p["workers"]]
                t = perf_counter_ns()
                execute(x, buffers[k], p, pool)
                elapsed = perf_counter_ns() - t
                if r >= 0:
                    rows[k].append(elapsed)
            for k in order:
                diff = float(np.max(np.abs(buffers[k] - buffers["serial"])))
                if not np.isfinite(diff):
                    raise ValueError("Non-finite output")
                errors[k] = max(errors[k], diff)
    return {
        "ns": rows,
        "max_abs": errors,
        "scope": "CPU synthetic float32 KV projection",
        "numpy": np.__version__,
        "tokens": tokens,
        "seed": seed,
    }


if __name__ == "__main__":
    print(json.dumps(measure(**json.load(sys.stdin)), allow_nan=False))
