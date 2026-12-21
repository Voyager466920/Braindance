"""Paired synthetic stress cases for first-chunk streaming policies."""


def challenge(i, split):
    """Return 32 deterministic [prefix, noise, goal, input_budget] cases.

    Each of eight contexts branches into four plausible endings. The entire
    pre-release information (including budget) is identical within a quartet.
    Any prefix calculation must therefore serve all four endings. Each budget
    occurs twice with all ending types. Compare policies on the same rows and
    inspect the worst branch as well as the mean. These deliberately balanced
    frequencies are unsuitable for estimating deployment prevalence.

    In line 0 the first two coordinates describe a stable object. The last
    coordinate can settle near either extreme, near neutral, or near the
    initial guess. Small object drift tests reliance on exact equality.
    In line 1 a minor clarification competes with near inversion, a single
    object-coordinate correction and a signed permutation. The latter two
    test corrections that a scalar rescaling of prefix intent cannot express.

    Development includes aligned, opposed, oblique and weak initial states.
    Test changes the coordinate ordering, includes mixed alignment and puts
    weak and saturated components side by side. This challenges fixed-axis
    shortcuts and checks sensitivity to neighboring coordinates without
    assuming a particular velocity field. Split-specific prefixes are
    disjoint by construction. Reordering breaks up contiguous quartets.
    """
    if i not in (0, 1) or split not in ("dev", "test"):
        raise ValueError("expected lineage 0 or 1 and split 'dev' or 'test'")

    # Each row is (prefix, initial noise, available input budget).
    if split == "dev":
        contexts = [
            ((0.91, 0.84, 0.78), (0.89, 0.82, 0.81), 2),
            ((-0.87, 0.73, -0.94), (0.83, -0.78, 0.89), 3),
            ((0.34, -0.86, 0.02), (-0.92, -0.38, 0.69), 4),
            ((-0.76, -0.49, 0.63), (0.03, -0.04, 0.01), 5),
            ((-0.42, 0.95, -0.12), (0.77, 0.34, -0.83), 2),
            ((0.82, -0.35, 0.91), (-0.01, 0.05, -0.03), 3),
            ((-0.93, -0.81, -0.79), (-0.9, -0.85, -0.75), 4),
            ((0.69, 0.55, -0.88), (-0.71, -0.53, 0.86), 5),
        ]
    else:
        contexts = [
            ((-0.03, -0.96, 0.97), (0.98, -0.92, -0.99), 4),
            ((0.97, 0.06, -0.99), (-0.96, 0.99, -0.94), 5),
            ((-0.98, 0.94, 0.004), (-0.97, -0.99, 0.02), 3),
            ((0.09, 0.88, -0.82), (-0.02, 0.91, 0.98), 2),
            ((0.94, -0.02, 0.96), (0.95, -0.98, -0.04), 5),
            ((-0.91, -0.07, -0.96), (0.03, -0.99, -0.98), 4),
            ((0.96, -0.97, -0.008), (-0.99, -0.94, 0.97), 2),
            ((-0.06, 0.99, 0.89), (-0.95, -0.97, 0.93), 3),
        ]

    def inward(x, amount):
        return x - amount if x > 0 else x + amount

    cases = []
    for k, (p, z, b) in enumerate(contexts):
        x, y, w = p
        d = 0.006 + 0.002 * k
        a, c, t = inward(x, d), inward(y, 0.7 * d), inward(w, 0.5 * d)
        if i == 0:
            u, v = (x, y) if k % 2 == 0 else (a, c)
            goals = [(u, v, r) for r in (-1 + d, 1 - d, -2 * d, t)]
        else:
            single = (-a, c, t) if abs(x) >= abs(y) else (a, -c, t)
            goals = [(a, c, t), (-a, -c, -t), single, (c, -t, a)]
        for goal in goals:
            cases.append([list(p), list(z), list(goal), b])
    from random import Random

    Random(1741 + 19 * i + (split == "test")).shuffle(cases)
    return cases
