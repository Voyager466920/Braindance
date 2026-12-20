"""Synthetic identities only. No HTP timing."""

import numpy as np

r = np.random.default_rng(919)


def rotate(x, offset):
    z = x[:, ::2] + 1j * x[:, 1::2]
    return z * np.exp(
        1j * (np.arange(len(z)) + offset)[:, None] * 10000.0 ** (-np.arange(8) / 8)
    )


def attention(q, k, v):
    scores = (q @ k.conj().T).real / 4
    u = np.exp(scores - scores.max(axis=1, keepdims=True))
    return (u @ v) / u.sum(axis=1, keepdims=True)


errors = []
for n in [1, 17, 256, 1024]:
    for _ in range(25):
        q, k, v = r.normal(size=(3, 50, 16))
        a, b = rotate(q, n), rotate(k, n)
        errors.append(
            [
                abs(attention(a, b, v)[:1] - attention(a[:1], b, v)).max(),
                abs(
                    attention(a, b, v) - attention(rotate(q, 0), rotate(k, 0), v)
                ).max(),
            ]
        )
print(np.max(errors, axis=0))
assert np.max(errors) < 1e-11
