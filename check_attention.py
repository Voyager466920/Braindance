"""Check split/merge arithmetic on synthetic inputs. No device timing."""
from math import exp, fsum
from random import Random


def stats(logits, values):
    m = max(logits)
    weights = [exp(x - m) for x in logits]
    return m, fsum(weights), [fsum(w * v for w, v in zip(weights, col))
                              for col in zip(*values)]


def merge(left, right):
    a, b, u = left
    c, d, v = right
    scale = max(a, c)
    x, y = exp(a - scale), exp(c - scale)
    return [(x * i + y * j) / (b * x + d * y) for i, j in zip(u, v)]


def check():
    rng = Random(17)
    worst = 0
    count = 0
    for prefix, suffix in [(1, 1), (64, 50), (512, 50), (1024, 50)]:
        for delta in [-90, -3, 0, 3, 90]:
            for _ in range(10):
                scores = [rng.gauss(0, 3) + (delta if i < prefix else 0)
                          for i in range(prefix + suffix)]
                values = [[rng.uniform(-1, 1) for _ in range(8)] for _ in scores]
                actual = merge(stats(scores[:prefix], values[:prefix]),
                               stats(scores[prefix:], values[prefix:]))
                _, den, num = stats(scores, values)
                worst = max(worst, max(abs(a - b / den) for a, b in zip(actual, num)))
                count += 1
    print(f"{count} float64 rows, max absolute error {worst:.3g}")
    assert worst < 1e-12


if __name__ == "__main__":
    check()
