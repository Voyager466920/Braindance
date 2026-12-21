"""Freeze two proposal sets, deduplicate schedules and evaluate on unseen sizes."""

import argparse
import random
import re
from pathlib import Path
from statistics import mean

from braindance_research.common.storage import digest, read, save
from braindance_research.experiments import bd_vla
from braindance_research.experiments.bd_lab import benchmark, metrics


def compare(path):
    rows = read(path / "train/results.json")
    controls = read(path / "control.json")
    assert len(rows) == len(controls) == 10
    pairs = [("ARIS", i + 1, p) for i, p in enumerate(controls)] + [
        ("Braindance", i + 1, r["proposal"]) for i, r in enumerate(rows)
    ]
    random.Random(724).shuffle(pairs)
    plans = {"serial": bd_vla.SERIAL, "overlap": bd_vla.OVERLAP}
    index = {digest(p): k for k, p in plans.items()}
    labels = {}
    blind = {}
    for j, (arm, i, p) in enumerate(pairs):
        key = chr(65 + j)
        plan = p["plan"]
        bd_vla.validate(plan)
        code = index.setdefault(digest(plan), key)
        plans[code] = plan
        labels[key] = {"arm": arm, "number": i, "code": code}

        def neutral(match):
            i = int(match.group(1))
            return (
                "비교안("
                + ",".join(
                    f"{k}={v}" for k, v in rows[i - 1]["proposal"]["plan"].items()
                )
                + ")"
            )

        prompt = dict(p)
        prompt["hypothesis"] = re.sub(r"(?i)g(10|[1-9])", neutral, p["hypothesis"])
        blind[key] = {"proposal": prompt, "measurements": {}}
    spec = {
        "plans": plans,
        "labels": labels,
        "proposals": pairs,
        "version": digest(Path(bd_vla.__file__).read_text()),
        "count": 60,
        "lengths": [257, 641, 896],
    }
    if (path / "freeze.json").exists() and digest(read(path / "freeze.json")) != digest(
        spec
    ):
        raise ValueError("Different holdout experiment")
    save(path / "freeze.json", spec)
    for size in spec["lengths"]:
        target = path / f"holdout-{size}.json"
        if not target.exists():
            save(target, benchmark(bd_vla.__file__, plans, size, 60, 31000 + size))
        raw = read(target)
        for key, entry in labels.items():
            blind[key]["measurements"][str(size)] = metrics(
                raw, entry["code"], 60, 1e-5
            )
    save(path / "blind.json", blind)
    save(path / "labels.json", labels)
    print(len(plans), "distinct schedules including baselines")
    return blind, labels


def audit(v):
    return v["correct"] and v["wins"] == 3 and min(v["N"], v["S"], v["F"]) >= 60


def report(path):
    blind, labels = read(path / "blind.json"), read(path / "labels.json")
    reviews = [read(path / f"judge{i}.json") for i in [1, 2]]
    table = {}
    for key, entry in labels.items():
        assert all(set(r) == set(labels) for r in reviews)
        assert all(
            type(r[key][k]) in (int, float) and 0 <= r[key][k] <= 100
            for r in reviews
            for k in "NSF"
        )
        ms = list(blind[key]["measurements"].values())
        table[key] = dict(
            **entry,
            **{k: mean(r[key][k] for r in reviews) for k in "NSF"},
            ratio=mean(m["relative"] for m in ms),
            serial=mean(m["vs_serial"] for m in ms),
            correct=all(m["correct"] for m in ms),
            wins=sum(m["relative"] > 1 for m in ms),
        )
    save(path / "table.json", table)
    passed = {k: v for k, v in table.items() if audit(v)}
    save(path / "audited.json", passed)
    print("External review and all three holdouts", list(passed))
    for arm in ["ARIS", "Braindance"]:
        subset = [v for v in table.values() if v["arm"] == arm]
        print(
            arm,
            {
                k: round(mean(r[k] for r in subset), 4)
                for k in ["N", "S", "F", "ratio", "serial", "wins"]
            },
        )
        print("Strongest p95 ratio", max(subset, key=lambda r: r["ratio"]))
        print(
            "Balanced",
            [
                (r["number"], round(r["ratio"], 3))
                for r in subset
                if min(r["N"], r["S"], r["F"]) >= 60
                and r["ratio"] >= 0.95
                and r["correct"]
            ],
        )


def restore(path, archive):
    """Unpack the published trial into a fresh directory for replay."""
    x = read(archive)
    path.mkdir(exist_ok=False, parents=True)
    train = path / "train"
    train.mkdir()
    (path / "task.txt").write_text(x["task"])
    save(path / "papers.json", x["papers"])
    save(path / "control.json", x["control"])
    for i, j in enumerate(x["judges"], 1):
        save(path / f"judge{i}.json", j)
    for i, row in enumerate(x["search"], 1):
        save(train / f"g{i}-author.json", row["proposal"])
        save(train / f"g{i}-judge.json", row["review"])
        for k in ("raw", "confirm"):
            name = f"g{i}-{k}.json"
            if name in x["raw"]:
                save(train / name, x["raw"][name])
    for n in [257, 641, 896]:
        name = f"holdout-{n}.json"
        save(path / name, x["holdout"][name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--restore", type=Path)
    args = parser.parse_args()
    if args.restore:
        restore(args.path, args.restore)
    elif args.report:
        report(args.path)
    else:
        compare(args.path)
