"""Diagnostic (no spec change): is the gamma bias from short chains or from the model? Full-length chains."""
import json
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from regime_lab.evaluation import dynamic_validation as V
from regime_lab.evaluation.dynamic_logit import build_design, gibbs
from regime_lab.models import diagnostics as dg

def one(args):
    name, rep, alpha = args
    g, tau, turn = V.SCENARIOS[name]
    P = V._panel("registry")
    rng = np.random.default_rng([2026, rep, list(V.SCENARIOS).index(name), 0])   # same data as the validation
    Y = V.simulate_y(P, alpha, g, tau, turn, rng)
    D = build_design(P, cre=True, y_override=Y)
    post = gibbs(D, chains=4, warmup=1000, draws=1000, seed=rep)
    gam = post["beta"][..., D.i_gamma]
    lo, hi = np.quantile(gam.ravel(), [.025, .975])
    return {"s": name, "true": g, "mean": float(gam.mean()), "median": float(np.median(gam)), "cover": bool(lo <= g <= hi),
            "rhat_g": float(dg.rhat(gam)), "rhat_tau": float(dg.rhat(post["tau"])), "ess_tau": float(dg.ess_bulk(post["tau"])),
            "tau_med": float(np.median(post["tau"]))}

if __name__ == "__main__":
    import os
    if os.path.exists("results/exploratory_h2/bias_diagnostic.json"):
        raise SystemExit("refusing to overwrite results/exploratory_h2/bias_diagnostic.json")
    val = json.load(open("results/exploratory_h2/validation.json"))
    jobs = [(n, r, val["scenarios"][f"registry/{n}"]["alpha"]) for n in ("i_difficulty_only", "ii_position_only", "vi_tau_zero") for r in range(30)]
    with ProcessPoolExecutor(10) as ex:
        R = list(ex.map(one, jobs))
    from regime_lab.util import exclusive_write_json
    exclusive_write_json("results/exploratory_h2/bias_diagnostic.json", R)
    for n in ("i_difficulty_only", "ii_position_only", "vi_tau_zero"):
        X = [r for r in R if r["s"] == n]; m = np.array([r["mean"] for r in X]); md = np.array([r["median"] for r in X])
        print(f"{n:20s} mean-bias {m.mean():+.3f} (mcse {m.std(ddof=1)/np.sqrt(len(m)):.3f})  median-bias {md.mean():+.3f}  cover {np.mean([r['cover'] for r in X]):.2f}  "
              f"rhat_g<=1.01 {np.mean([r['rhat_g']<=1.01 for r in X]):.2f}  rhat_tau<=1.01 {np.mean([r['rhat_tau']<=1.01 for r in X]):.2f}  "
              f"median ESS_tau {np.median([r['ess_tau'] for r in X]):.0f}  median tau-hat {np.median([r['tau_med'] for r in X]):.2f} (true {V.SCENARIOS[n][1]})")
