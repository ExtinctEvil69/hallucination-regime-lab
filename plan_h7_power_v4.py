"""Corrected and additional H7 planning stresses (planning only; SYNTHETIC; no model calls, no H7 data).

Saves, as a versioned artifact, the independent reviewer's round-23 checks (review-23-independent.md §2 and appendix)
for the candidate design N = 6,000, R = 2:
  S1  variance correctly inflated (mean-preserving mixture of +-1 dossiers, no effect-lowering clipping);
  S2  binary mechanism in which the variance grows with the effect (down-flip fraction w, up-flip solved for theta);
  S3  unequal absolute effects in the two domains;
  S4  O1 different-entity follow-up (Part A n scaled by 0.52 registry / 0.63 clinical);
  R   replicate comparison with 1% unresolved outcomes: (6000, 2), (6000, 4), (3000, 4).
Imports plan_h7_power_v3.py read-only. Writes results/h7_prefix/planning/power_v4.json (exclusive creation).
"""
import itertools
import math

import numpy as np

import plan_h7_power_v3 as p3
from regime_lab.evaluation import h6_prefix as h6

STUDIES = 1000
OUT = p3.h7.OUT / "planning" / "power_v4.json"
A, DEL = p3.ALPHA, p3.DELTA


def n_draw(rng, part, dom, N):
    k, n0 = p3.YIELD[(part, dom)]
    return int(rng.binomial(N, rng.beta(k + 1, n0 - k + 1)))


def mix_study(rng, pools, part, dom, N, R, theta, f=0.06):
    O, S = pools[(part, dom)]
    n = n_draw(rng, part, dom, N)
    b = rng.integers(0, len(O), len(O)); Ob, Sb = O[b], S[b]; c = (Sb - Ob).mean()
    idx = rng.integers(0, len(Ob), n); cols = np.argsort(rng.random((n, 4)), 1)[:, :R]
    d = (np.take_along_axis(Sb[idx], cols, 1) - np.take_along_axis(Ob[idx], cols, 1)).mean(1)
    d = theta / (1 - f) + d - c
    mix = rng.random(n) < f
    d[mix] = np.where(rng.random(mix.sum()) < .5, 1., -1.)
    d = np.clip(d, -1, 1)
    return p3.eb_lo(d, A), p3.eb_hi(d, A)


def flip_study(rng, pools, part, dom, N, R, theta, w):
    O, S = pools[(part, dom)]
    n = n_draw(rng, part, dom, N)
    p = O[rng.integers(0, len(O), len(O))].mean(1); pbar = p.mean()
    u = min((theta + w * pbar) / ((1 - w) * (1 - pbar)), 1.0)
    pd = p[rng.integers(0, len(p), n)]
    o = (rng.random((n, R)) < pd[:, None]).astype(float)
    s = (rng.random((n, R)) < pd[:, None]).astype(float)
    down = rng.random(n) < w; up = ~down & (rng.random(n) < u)
    s[down] = 0.; s[up] = 1.
    d = (s - o).mean(1)
    return p3.eb_lo(d, A), p3.eb_hi(d, A)


def joint(rng, study_reg, study_cli):
    ev = {"both_increase": 0, "both_no_inc_gt_delta": 0, "reg_increase": 0, "reg_no_inc_gt_delta": 0}
    for _ in range(STUDIES):
        lr, hr = study_reg(rng)
        lc, hc = study_cli(rng)
        ev["both_increase"] += (lr > 0) and (lc > 0)
        ev["both_no_inc_gt_delta"] += (hr < DEL) and (hc < DEL)
        ev["reg_increase"] += lr > 0
        ev["reg_no_inc_gt_delta"] += hr < DEL
    return {k: v / STUDIES for k, v in ev.items()}


def main():
    rng = np.random.default_rng(20283)
    pools = {(p, d): p3.pool(d, p == "A") for p in ("A", "B") for d in ("registry", "clinical")}
    res = {"synthetic": True, "studies_per_cell": STUDIES, "seed": 20283, "design": {"N": 6000, "R": 2},
           "source": "review-23-independent.md §2 and appendix (independent reviewer's checks), saved as a versioned artifact",
           "S1_variance_inflated_correctly": {}, "S2_variance_grows_with_effect": {}, "S3_unequal_effects": {},
           "S4_O1_subset": {}, "R_comparison_1pct_unresolved": {}}
    for th in (0.05, 0.07):
        res["S1_variance_inflated_correctly"][f"A theta={th}"] = joint(
            rng, lambda r: mix_study(r, pools, "A", "registry", 6000, 2, th), lambda r: mix_study(r, pools, "A", "clinical", 6000, 2, th))
    for part, thetas in (("A", (0.05, 0.07)), ("B", (0.0, 0.02, 0.03))):
        for w in (0.0, 0.36):
            for th in thetas:
                res["S2_variance_grows_with_effect"][f"{part} w={w} theta={th}"] = joint(
                    rng, lambda r: flip_study(r, pools, part, "registry", 6000, 2, th, w),
                    lambda r: flip_study(r, pools, part, "clinical", 6000, 2, th, w))
    for part, tr, tc in (("A", 0.05, 0.025), ("A", 0.05, 0.035), ("A", 0.07, 0.035), ("B", 0.03, 0.015)):
        res["S3_unequal_effects"][f"{part} registry={tr} clinical={tc}"] = joint(
            rng, lambda r: p3.one_study(r, *pools[(part, "registry")], part, "registry", 6000, 2, tr, 0.0, 1.0)[:2],
            lambda r: p3.one_study(r, *pools[(part, "clinical")], part, "clinical", 6000, 2, tc, 0.0, 1.0)[:2])
    for th in (0.03, 0.05, 0.07):
        res["S4_O1_subset"][f"theta={th}"] = joint(
            rng, lambda r: p3.one_study(r, *pools[("A", "registry")], "A", "registry", int(6000 * 0.52), 2, th, 0.0, 1.0)[:2],
            lambda r: p3.one_study(r, *pools[("A", "clinical")], "A", "clinical", int(6000 * 0.63), 2, th, 0.0, 1.0)[:2])
    for N, R in ((6000, 2), (6000, 4), (3000, 4)):
        res["R_comparison_1pct_unresolved"][f"N={N} R={R} A theta=0.05"] = joint(
            rng, lambda r: p3.one_study(r, *pools[("A", "registry")], "A", "registry", N, R, 0.05, 0.01, 1.0)[:2],
            lambda r: p3.one_study(r, *pools[("A", "clinical")], "A", "clinical", N, R, 0.05, 0.01, 1.0)[:2])
        res["R_comparison_1pct_unresolved"][f"N={N} R={R} B theta=0.02"] = joint(
            rng, lambda r: p3.one_study(r, *pools[("B", "registry")], "B", "registry", N, R, 0.02, 0.01, 1.0)[:2],
            lambda r: p3.one_study(r, *pools[("B", "clinical")], "B", "clinical", N, R, 0.02, 0.01, 1.0)[:2])
    h6.durable_exclusive_write(OUT, res)
    for sec, cells in res.items():
        if isinstance(cells, dict) and cells and isinstance(next(iter(cells.values())), dict):
            print(sec)
            for k, v in cells.items():
                print(f"  {k}: " + "  ".join(f"{kk}={vv:.3f}" for kk, vv in v.items()))


if __name__ == "__main__":
    main()
