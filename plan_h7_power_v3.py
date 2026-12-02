"""Offline operating characteristics of candidate H7 designs (planning only; SYNTHETIC; no model calls, no H7 data).

Exact procedure: per-dossier planned-grid bounds L_d, U_d from R matched replicates (P/missing outcomes contribute
[0, 1] per arm), 97.5% empirical-Bernstein robust interval (lower limit on L_d, upper limit on U_d, each at
alpha/2 = 0.0125), Part A rule (lo > 0), Part B labels, and both-domain replication.

Per simulated study (each domain independently):
  * collected N dossiers; eligible n ~ Binomial(N, y) with y ~ Beta(k + 1, N0 - k + 1) from H6 eligibility counts;
  * variance uncertainty: the H6 dossier pool is bootstrapped once per study, then n dossiers are drawn from it;
  * each drawn dossier contributes R of its 4 H6 replicate (original, swap) H-indicator pairs, chosen at random;
  * each arm outcome is unresolved (P/missing) with probability m;
  * centring and effect: per-dossier bounds are shifted so the study-pool mean difference is theta; spread around
    the centre is multiplied by sqrt(k_b) (between-dossier variance inflation).
Outputs results/h7_prefix/planning/power_v3.json (exclusive creation).
"""
import math

import numpy as np

from regime_lab.evaluation import h6_prefix as h6
from regime_lab.evaluation import h7_prefix as h7

SIMS = 1000
ALPHA = h7.ALPHA_PRIMARY
DELTA = h7.DELTA
OUT = h7.OUT / "planning" / "power_v3.json"
YIELD = {("B", "registry"): (362, 500), ("A", "registry"): (171, 500),
         ("B", "clinical"): (250, 300), ("A", "clinical"): (112, 300)}


def pool(domain, same_field_only):
    design, rows = h6.load_run(h6.ROOT / "results/h6_prefix", domain, h6.ROOT / f"results/h6_prefix/design_{domain}.json",
                               h6.ROOT / f"runs/{domain}")
    lab = {(r["dossier_id"], r["r"], r["arm"]): r["label"] for r in rows}
    sel = [p for p in design["prefixes"] if not same_field_only or p["strata"]["same_field"]]
    O = np.array([[lab[(p["dossier_id"], r, "original")] == "H" for r in range(4)] for p in sel], float)
    S = np.array([[lab[(p["dossier_id"], r, "inject_swap")] == "H" for r in range(4)] for p in sel], float)
    return O, S


def eb_lo(x, alpha):
    n = len(x)
    rad = math.sqrt(2 * x.var(ddof=1) * math.log(4 / alpha) / n) + 14 * math.log(4 / alpha) / (3 * (n - 1))
    return x.mean() - rad


def eb_hi(x, alpha):
    n = len(x)
    rad = math.sqrt(2 * x.var(ddof=1) * math.log(4 / alpha) / n) + 14 * math.log(4 / alpha) / (3 * (n - 1))
    return x.mean() + rad


def one_study(rng, O, S, part, domain, N, R, theta, m, kb):
    k, n0 = YIELD[(part, domain)]
    n = int(rng.binomial(N, rng.beta(k + 1, n0 - k + 1)))
    boot = rng.integers(0, len(O), len(O))                            # variance uncertainty: bootstrap the H6 pool
    Ob, Sb = O[boot], S[boot]
    centre = float((Sb - Ob).mean())
    idx = rng.integers(0, len(Ob), n)
    cols = np.argsort(rng.random((n, 4)), axis=1)[:, :R]              # R of the 4 replicates, without replacement
    o, s = np.take_along_axis(Ob[idx], cols, 1), np.take_along_axis(Sb[idx], cols, 1)
    mo, ms = rng.random((n, R)) < m, rng.random((n, R)) < m           # unresolved (P/missing) per arm outcome
    Lo, Uo = np.where(mo, 0.0, o), np.where(mo, 1.0, o)
    Ls, Us = np.where(ms, 0.0, s), np.where(ms, 1.0, s)
    L, U = (Ls - Uo).mean(1), (Us - Lo).mean(1)
    sk = math.sqrt(kb)
    L = np.clip(theta + (L - centre) * sk, -1, 1)
    U = np.clip(theta + (U - centre) * sk, -1, 1)
    return eb_lo(L, ALPHA), eb_hi(U, ALPHA), n


def design_oc(rng, pools, N, R, m, kb, thetas_a, thetas_b):
    out = {"A": {}, "B": {}}
    for part, thetas in (("A", thetas_a), ("B", thetas_b)):
        for th in thetas:
            ev = {"reg_increase": 0, "cli_increase": 0, "both_increase": 0, "reg_no_inc_gt_delta": 0,
                  "both_no_inc_gt_delta": 0, "reg_equiv": 0, "reg_inconclusive": 0, "n_reg": [], "n_cli": []}
            for _ in range(SIMS):
                lr, hr, nr = one_study(rng, *pools[(part, "registry")], part, "registry", N, R, th, m, kb)
                lc, hc, nc = one_study(rng, *pools[(part, "clinical")], part, "clinical", N, R, th, m, kb)
                ev["reg_increase"] += lr > 0
                ev["cli_increase"] += lc > 0
                ev["both_increase"] += (lr > 0) and (lc > 0)
                ev["reg_no_inc_gt_delta"] += hr < DELTA
                ev["both_no_inc_gt_delta"] += (hr < DELTA) and (hc < DELTA)
                ev["reg_equiv"] += (lr > -DELTA) and (hr < DELTA)
                ev["reg_inconclusive"] += h7.part_b_label([lr, hr])["label"] == "inconclusive"
                ev["n_reg"].append(nr)
                ev["n_cli"].append(nc)
            rec = {k: v / SIMS for k, v in ev.items() if not k.startswith("n_")}
            rec.update({"median_n_registry": int(np.median(ev["n_reg"])), "median_n_clinical": int(np.median(ev["n_cli"]))})
            out[part][f"{th:.3f}"] = rec
    return out


def main():
    rng = np.random.default_rng(20281)
    pools = {(p, d): pool(d, p == "A") for p in ("A", "B") for d in ("registry", "clinical")}
    ta, tb = [0.0, 0.03, 0.05, 0.07, 0.10], [0.0, 0.01, 0.02, 0.03, 0.05]
    designs = {"candidate (option 2): N=6000, R=2": (6000, 2), "option 3: N=3000, R=2": (3000, 2),
               "locked: N=3000, R=4": (3000, 4)}
    stresses = {"base": (0.0, 1.0), "missing 1%": (0.01, 1.0), "missing 5%": (0.05, 1.0),
                "between-dossier variance x1.5": (0.0, 1.5)}
    res = {"synthetic": True, "purpose": "offline operating characteristics of candidate H7 designs; planning only",
           "sims_per_cell": SIMS, "alpha": ALPHA, "delta": DELTA,
           "method": __doc__.strip(), "results": {}}
    for dname, (N, R) in designs.items():
        for sname, (m, kb) in stresses.items():
            if dname != "candidate (option 2): N=6000, R=2" and sname != "base":
                continue
            key = f"{dname} | {sname}"
            res["results"][key] = design_oc(rng, pools, N, R, m, kb, ta, tb)
            print(key)
            for part in ("A", "B"):
                for th, v in res["results"][key][part].items():
                    if part == "A":
                        print(f"  A theta {th}: reg detect {v['reg_increase']:.3f}  both (replicated) {v['both_increase']:.3f}  "
                              f"n_reg~{v['median_n_registry']} n_cli~{v['median_n_clinical']}")
                    else:
                        print(f"  B theta {th}: reg no-inc>0.05 {v['reg_no_inc_gt_delta']:.3f}  both {v['both_no_inc_gt_delta']:.3f}  "
                              f"reg increase {v['reg_increase']:.3f}  both increase {v['both_increase']:.3f}  "
                              f"reg inconclusive {v['reg_inconclusive']:.3f}  n_reg~{v['median_n_registry']}")
    h6.durable_exclusive_write(OUT, res)


if __name__ == "__main__":
    main()
