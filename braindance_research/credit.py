"""Deferred credit from verified descendant interventions, independent of text scoring."""


def rewards(rows):
    totals = {}
    events = []
    seen = set()
    for row in rows:
        g = row["generation"]
        if g in seen:
            raise ValueError("Duplicate generation")
        seen.add(g)
        ancestor = row["proposal"]["reuse"]
        if not ancestor:
            continue
        if not 0 < ancestor < g or ancestor not in seen:
            raise ValueError("Unknown ancestor")
        trials = [row[k] for k in ("dev", "challenge")]
        if not all(t["exact"] for t in trials):
            continue
        # In this protocol the fourth timing slot is the same child without the ancestor.
        legacy = min(t["parent_gain"] for t in trials)
        innovation = min(t["gain"] for t in trials)
        if min(legacy, innovation) < 1.03:
            continue
        reward = round(min(legacy - 1, 1) * 0.85 ** (g - ancestor - 1), 6)
        totals[ancestor] = round(totals.get(ancestor, 0) + reward, 6)
        events.append(
            dict(
                ancestor=ancestor,
                descendant=g,
                reward=reward,
                legacy_gain=legacy,
                new_gain=innovation,
            )
        )
    return totals, events
