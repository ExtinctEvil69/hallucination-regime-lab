"""Polya-Gamma PG(1, z) sampling (Polson, Scott & Windle, 2013; Devroye alternating-series method).

`sample_pg1` is the exact sampler used for inference. `reference_pg1_sumgamma` is an *independent* algorithm,
the truncated infinite-convolution representation

    omega = 1/(2 pi^2) * sum_k g_k / ((k - 1/2)^2 + z^2 / (4 pi^2)),   g_k ~ Gamma(1, 1),

with a deterministic tail-mean correction. It is used only for validation and shares no code with the
exact sampler.
"""
from __future__ import annotations

import numpy as np
from scipy.special import log_ndtr

_T = 0.64                     # truncation point of the J*(1, z) envelope
_PI2 = np.pi ** 2
_MAX_ROUNDS = 10_000          # outer proposal rounds before failing loudly
_MAX_TERMS = 1_000            # alternating-series terms before failing loudly


def _a_n(n: int, x: np.ndarray) -> np.ndarray:
    """Piecewise series coefficient a_n(x) of the J*(1, 0) density."""
    k = n + 0.5
    with np.errstate(over="ignore", under="ignore", divide="ignore", invalid="ignore"):
        right = np.pi * k * np.exp(-k * k * _PI2 * x / 2.0)
        left = np.pi * k * (2.0 / (np.pi * x)) ** 1.5 * np.exp(-2.0 * k * k / x)
    return np.where(x > _T, right, left)


def _trunc_igauss(z: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Inverse-Gaussian(mu = 1/z, lambda = 1) truncated to (0, T). z >= 0 is the *halved* tilt."""
    out = np.empty_like(z)
    big_mu = z < 1.0 / _T                                    # mu = 1/z > T  (includes z == 0)
    # --- mu > T: proposal X = T / (1 + T E)^2 from the truncated Levy part, accept w.p. exp(-z^2 X / 2)
    idx = np.flatnonzero(big_mu)
    rounds = 0
    while idx.size:
        rounds += 1
        if rounds > _MAX_ROUNDS:
            raise RuntimeError("truncated inverse-Gaussian (mu > T) did not terminate")
        n = idx.size
        e1, e2 = rng.exponential(size=n), rng.exponential(size=n)
        bad = e1 * e1 > 2.0 * e2 / _T
        while bad.any():
            e1[bad], e2[bad] = rng.exponential(size=bad.sum()), rng.exponential(size=bad.sum())
            bad = e1 * e1 > 2.0 * e2 / _T
        x = _T / (1.0 + _T * e1) ** 2
        acc = rng.random(n) <= np.exp(-0.5 * z[idx] ** 2 * x)
        out[idx[acc]] = x[acc]
        idx = idx[~acc]
    # --- mu <= T: standard IG draw (Michael-Schucany-Haas), retried until X <= T
    idx = np.flatnonzero(~big_mu)
    rounds = 0
    while idx.size:
        rounds += 1
        if rounds > _MAX_ROUNDS:
            raise RuntimeError("truncated inverse-Gaussian (mu <= T) did not terminate")
        mu = 1.0 / z[idx]
        y = rng.standard_normal(idx.size) ** 2
        x = mu + 0.5 * mu * mu * y - 0.5 * mu * np.sqrt(4.0 * mu * y + (mu * y) ** 2)
        flip = rng.random(idx.size) > mu / (mu + x)
        x = np.where(flip, mu * mu / x, x)
        ok = x <= _T
        out[idx[ok]] = x[ok]
        idx = idx[~ok]
    return out


def sample_pg1(z, rng: np.random.Generator) -> np.ndarray:
    """Exact PG(1, z) draws, elementwise over array `z` (any shape)."""
    z_in = np.asarray(z, dtype=float)
    shape = z_in.shape
    zh = np.abs(z_in).ravel() / 2.0                         # J*(1, z/2) parameterisation
    if not np.all(np.isfinite(zh)):
        raise ValueError("non-finite z")
    K = _PI2 / 8.0 + zh * zh / 2.0
    log_p = np.log(np.pi / (2.0 * K)) - K * _T
    rt = np.sqrt(1.0 / _T)
    log_pig = np.logaddexp(log_ndtr(rt * (_T * zh - 1.0)), 2.0 * zh + log_ndtr(-rt * (_T * zh + 1.0)))
    log_q = np.log(2.0) - zh + log_pig
    prob_exp = 1.0 / (1.0 + np.exp(log_q - log_p))          # p / (p + q), computed stably
    out = np.empty_like(zh)
    pending = np.arange(zh.size)
    for _ in range(_MAX_ROUNDS):
        if pending.size == 0:
            return (out / 4.0).reshape(shape)
        zp, Kp = zh[pending], K[pending]
        use_exp = rng.random(pending.size) < prob_exp[pending]
        x = np.empty(pending.size)
        x[use_exp] = _T + rng.exponential(size=use_exp.sum()) / Kp[use_exp]
        if (~use_exp).any():
            x[~use_exp] = _trunc_igauss(zp[~use_exp], rng)
        s = _a_n(0, x)
        y = rng.random(pending.size) * s
        decided = np.zeros(pending.size, bool)
        accepted = np.zeros(pending.size, bool)
        for n in range(1, _MAX_TERMS + 1):
            live = ~decided
            if not live.any():
                break
            a = _a_n(n, x)
            if n % 2 == 1:
                s = np.where(live, s - a, s)
                acc = live & (y <= s)
                accepted |= acc
                decided |= acc
            else:
                s = np.where(live, s + a, s)
                decided |= live & (y > s)
        else:
            raise RuntimeError("alternating series did not terminate within _MAX_TERMS")
        out[pending[accepted]] = x[accepted]
        pending = pending[~accepted]
    raise RuntimeError("PG(1, z) sampler did not terminate within _MAX_ROUNDS")


def reference_pg1_sumgamma(z, size: int, rng: np.random.Generator, terms: int = 2000) -> np.ndarray:
    """Independent reference: truncated sum-of-gammas representation of PG(1, z) (validation only)."""
    z = float(z)
    k = np.arange(1, terms + 1) - 0.5
    denom = k * k + z * z / (4.0 * _PI2)
    g = rng.exponential(size=(size, terms))
    head = (g / denom).sum(1) / (2.0 * _PI2)
    kt = np.arange(terms + 1, terms + 200_001) - 0.5            # tail mean (deterministic)
    tail = (1.0 / (kt * kt + z * z / (4.0 * _PI2))).sum() / (2.0 * _PI2)
    return head + tail


def pg1_mean(z):
    z = np.abs(np.asarray(z, float))
    small = z < 1e-4
    with np.errstate(divide="ignore", invalid="ignore"):
        m = np.tanh(z / 2.0) / (2.0 * z)
    return np.where(small, 0.25 - z * z / 48.0, m)


def pg1_var(z):
    z = np.abs(np.asarray(z, float))
    small = z < 1e-2
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        v = (np.sinh(z) - z) / (4.0 * z ** 3 * np.cosh(z / 2.0) ** 2)
    return np.where(small, 1.0 / 24.0 - z * z / 240.0, v)


def pg1_laplace(z, s):
    """E[exp(-s * omega)] for omega ~ PG(1, z)."""
    return np.cosh(z / 2.0) / np.cosh(np.sqrt(z * z / 4.0 + s / 2.0))
