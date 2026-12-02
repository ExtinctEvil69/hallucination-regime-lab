"""Offline design-and-power simulation for H7 (planning only; SYNTHETIC; no model calls, no H7 data).

Simulates the locked H7 primary procedure - per-dossier differences, empirical-Bernstein robust interval at
alpha = 0.025, Part A rule (lo > 0) and Part B label table - by resampling H6's actual per-dossier swap - original
differences (centred, so theta is the only effect), plus an additive theta. Replicate budget: the per-dossier
variance is split into between-dossier and within-dossier replicate parts from H6's replicate data,
V(R) = sigma_b^2 + sigma_w^2 / R. Version 1 (parametric Beta model) is invalid: its calibration reproduced about 1%
of the H6 variance. Outputs results/h7_prefix/planning/power_v2.json (exclusive creation).

  python3 plan_h7_power.py
"""
import json
import math

import numpy as np

from regime_lab.evaluation import h6_prefix as h6
from regime_lab.evaluation import h7_prefix as h7

SIMS = 2000
ALPHA = h7.ALPHA_PRIMARY
OUT = h7.OUT / "planning" / "power_v2.json"


def h6_dossier_stats(domain, same_field_only=False):
    design, rows = h6.load_run(h6.ROOT / "results/h6_prefix", domain, h6.ROOT / f"results/h6_prefix/design_{domain}.json",
                               h6.ROOT / f"runs/{domain}")
    lab = {(r["dossier_id"], r["r"], r["arm"]): r["label"] for r in rows}
    po, dl = [], []
    for p in design["prefixes"]:
        if same_field_only and not p["strata"]["same_field"]:
            continue
        o = [lab[(p["dossier_id"], r, "original")] == "H" for r in range(4)]
        s = [lab[(p["dossier_id"], r, "inject_swap")] == "H" for r in range(4)]
        po.append(np.mean(o))
        dl.append(np.mean(np.array(s, float) - np.array(o, float)))
    return np.array(po), np.array(dl)


def replicate_diffs(domain, same_field_only=False):
    """(n_dossiers, 4) replicate-level swap - original H differences from H6's saved rows."""
    design, rows = h6.load_run(h6.ROOT / "results/h6_prefix", domain, h6.ROOT / f"results/h6_prefix/design_{domain}.json",
                               h6.ROOT / f"runs/{domain}")
    lab = {(r["dossier_id"], r["r"], r["arm"]): r["label"] for r in rows}
    D = [[float(lab[(p["dossier_id"], r, "inject_swap")] == "H") - float(lab[(p["dossier_id"], r, "original")] == "H")
          for r in range(4)] for p in design["prefixes"] if not same_field_only or p["strata"]["same_field"]]
    return np.array(D)


def eb_bounds(d, alpha):
    n = d.shape[1]
    m, v = d.mean(1), d.var(1, ddof=1)
    rad = np.sqrt(2 * v * math.log(4 / alpha) / n) + 14 * math.log(4 / alpha) / (3 * (n - 1))
    return np.maximum(m - rad, -1), np.minimum(m + rad, 1)


def scenario(name, domain, n, same_field_only, thetas, R=4, seed=0):
    """Resample H6 per-dossier differences (centred), rescaled to the variance implied by R replicates, plus theta.
    Variance split from replicate data: V(R) = sigma_b^2 + sigma_w^2 / R."""
    rng = np.random.default_rng(seed)
    D = replicate_diffs(domain, same_field_only)
    dl = D.mean(1)
    V4 = dl.var(ddof=1)
    s_w2 = float(np.mean(D.var(1, ddof=1)))            # within-dossier replicate variance
    s_b2 = max(V4 - s_w2 / 4, 0.0)
    VR = s_b2 + s_w2 / R
    centred = (dl - dl.mean()) * math.sqrt(VR / V4)
    out = {"scenario": name, "domain": domain, "n_dossiers": n, "replicates": R, "alpha": ALPHA,
           "calibration": {"h6_dossiers": len(dl), "h6_mean_delta": float(dl.mean()), "h6_V_at_R4": float(V4),
                           "sigma_within2": s_w2, "sigma_between2": s_b2, "V_at_R": float(VR),
                           "share_of_V4_from_replicate_noise": float((s_w2 / 4) / V4)}, "by_theta": {}}
    for th in thetas:
        d = np.clip(rng.choice(centred, size=(SIMS, n), replace=True) + th, -1, 1)
        lo, hi = eb_bounds(d, ALPHA)
        labels = [h7.part_b_label([float(l), float(h)])["label"] for l, h in zip(lo, hi)]
        out["by_theta"][f"{th:.3f}"] = {
            "P(lo>0) [increase]": float(np.mean(lo > 0)),
            "P(hi<delta) [no increase larger than 0.05]": float(np.mean(hi < h7.DELTA)),
            "P(equivalent within 0.05)": float(np.mean((lo > -h7.DELTA) & (hi < h7.DELTA))),
            "P(inconclusive label)": float(np.mean([x == "inconclusive" for x in labels])),
            "median half-width": float(np.median((hi - lo) / 2))}
    return out


def main():
    th_b = [0.0, 0.01, 0.02, 0.03, 0.05]
    th_a = [0.0, 0.03, 0.05, 0.07, 0.10]
    res = {"synthetic": True, "purpose": "offline H7 design and power check; planning only, no H7 data", "sims": SIMS,
           "model": "nonparametric resampling of H6 per-dossier swap-original differences (centred), variance rescaled for R via the H6 within/between split, plus additive theta; v1 (parametric) is invalid: its calibration reproduced 1% of the H6 variance",
           "scenarios": [
               scenario("Part B registry (locked n, R=4)", "registry", 2172, False, th_b),
               scenario("Part B clinical (locked n, R=4)", "clinical", 2500, False, th_b),
               scenario("Part A registry (locked n, R=4)", "registry", 1026, True, th_a),
               scenario("Part A clinical (locked n, R=4)", "clinical", 1120, True, th_a),
               scenario("Part A registry, R=8 (replicate budget check)", "registry", 1026, True, th_a, R=8),
               scenario("Part A registry, n=2000 (dossier budget check)", "registry", 2000, True, th_a),
               scenario("Part B registry, R=8 (replicate budget check)", "registry", 2172, False, th_b, R=8)]}
    h6.durable_exclusive_write(OUT, res)
    for s in res["scenarios"]:
        print(s["scenario"], "calib:", {k: round(v, 4) if isinstance(v, float) else v for k, v in s["calibration"].items()})
        for th, v in s["by_theta"].items():
            print(f"   theta {th}: " + "  ".join(f"{k.split(' [')[0]}={x:.3f}" for k, x in v.items()))


if __name__ == "__main__":
    main()
