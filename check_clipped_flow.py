"""Check the restricted recurrence from line 0 generation 5 over all int8 inputs."""

from random import Random


def clip(x, low, high):
    return min(high, max(low, x))


def compare(offsets, limits):
    # The reference materializes every row after every step.
    initial = list(range(-128, 128))
    reference = initial[:]
    for b, cap in zip(offsets, limits):
        reference = [clip((x + b) // 2, -cap, cap) for x in reference]

    # The candidate carries one offset and the images of both domain endpoints.
    low, high, carry = -128, 127, 0
    for i, (b, cap) in enumerate(zip(offsets, limits)):
        low = clip((low + b) // 2, -cap, cap)
        high = clip((high + b) // 2, -cap, cap)
        carry += b << i
    candidate = [clip((x + carry) >> len(offsets), low, high) for x in initial]
    return sum(x != y for x, y in zip(reference, candidate))


if __name__ == "__main__":
    rng = Random(14)
    errors = 0
    for _ in range(4096):
        errors += compare(
            [rng.randint(-220, 220) for _ in range(8)],
            [rng.randint(0, 127) for _ in range(8)],
        )
    print(f"{errors} mismatches over {4096 * 256} input and schedule pairs")
    if errors:
        raise SystemExit(1)
