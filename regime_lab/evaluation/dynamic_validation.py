"""Pre-registered validation of the hierarchical dynamic logit (simulation on real question plans + SBC).

Scenarios (gamma, tau, turn effect); event rates calibrated to each domain's observed H prevalence:
  i  difficulty only      (0.0, 1.5, flat)      iv both nuisances (0.0, 1.5, rising)
  ii position only        (0.0, 0.0, rising)    v  negative        (-0.7, 1.0, flat)
  iii true dependence     (1.0, 1.0, flat)      vi tau boundary    (0.0, 0.0, flat)
Question-type effects in the data-generating process: lookup 0, prior_ref 0.5, ambiguous 0.3, missing 1.2.
Pass (registry-like, scenarios i-iv): coverage of gamma >= 0.90; |mean bias| < 2 MCSE; wrong-sign or
false exclusion of zero in <= 5% of replicates. Clinical-like results are reported as is.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.special import expit
from scipy.stats import chisquare

from .dynamic_logit import T, ape, build_design, gibbs, load_panel

SCENARIOS = {"i_difficulty_only": (0.0, 1.5, "flat"), "ii_position_only": (0.0, 0.0, "rising"),
             "iii_true_dependence": (1.0, 1.0, "flat"), "iv_both_nuisances": (0.0, 1.5, "rising"),
             "v_negative": (-0.7, 1.0, "flat"), "vi_tau_zero": (0.0, 0.0, "flat")}
QEFF = {"lookup": 0.0, "prior_ref": 0.5, "ambiguous": 0.3, "missing": 1.2}
TURN = {"flat": np.zeros(T), "rising": np.array([0.0, 0.0, 0.4, 0.8, 1.2, 1.6])}
PREV = {"registry": 0.062, "clinical": 0.031}
# chain schedule per kernel: v1 as actually run (a declared deviation from the 4x(1000+1000) pre-registration);
# v2 uses the pre-registered schedule (PREREG_v2.md). SBC schedule is identical for both.
SCHEDULE = {"v1": (2, 500, 500), "v2": (4, 1000, 1000), "v3": (4, 1000, 8000)}
# per-fit-gate population-APE draws as actually run (v1/v2 deviation D2) and as pre-registered for v3
GATE_POP_REPS = {"v1": 4, "v2": 4, "v3": 20}
# SBC: (warm-up, draws, thin) -> 99 retained ranks; v3 thinning declared in PREREG_v3.md
SBC_SCHEDULE = {"v1": (400, 396, 4), "v2": (400, 396, 4), "v3": (1000, 3960, 40)}
_P = {}


def _panel(dom):
    if dom not in _P:
        _P[dom] = load_panel(f"runs/{dom}")
    return _P[dom]


def simulate_y(P, alpha, gamma, tau, turn, rng):
    N = P["y"].shape[0]
    q = np.vectorize(QEFF.get)(P["qtype"])
    d = rng.normal(0, tau, N) if tau > 0 else np.zeros(N)
    Y = np.zeros((N, T), int)
    for t in range(T):
        eta = alpha + TURN[turn][t] + q[:, t] + d + (gamma * Y[:, t - 1] if t else 0.0)
        Y[:, t] = (rng.random(N) < expit(eta)).astype(int)
    return Y


def calibrate_alpha(P, gamma, tau, turn, target, seed=0):
    lo, hi = -12.0, 4.0
    for _ in range(40):
        mid = (lo + hi) / 2
        prev = np.mean([simulate_y(P, mid, gamma, tau, turn, np.random.default_rng([seed, k])).mean() for k in range(10)])
        lo, hi = (mid, hi) if prev < target else (lo, mid)
    return (lo + hi) / 2


def _one_sim(args):
    """One simulation fit. Any exception in design, sampling, APE or diagnostics is a counted failure (no retries)."""
    dom, name, rep, alpha, kernel = args
    try:                                                      # everything after unpacking: failures are counted
        from ..models import diagnostics as dg
        gamma, tau, turn = SCENARIOS[name]
        P = _panel(dom)
        rng = np.random.default_rng([2026, rep, list(SCENARIOS).index(name), ("registry", "clinical").index(dom)])  # fixed seeds
        Y = simulate_y(P, alpha, gamma, tau, turn, rng)
        D = build_design(P, cre=True, y_override=Y)
        C, W, S = SCHEDULE[kernel]
        post = gibbs(D, chains=C, warmup=W, draws=S, seed=rep, kernel=kernel)
        gam = post["beta"][..., D.i_gamma].ravel()
        lo, hi = np.quantile(gam, [.025, .975])
        ex, pop = ape(D, post, pop_reps=GATE_POP_REPS[kernel], seed=rep)
        alpha_d = post["beta"][..., D.names.index("intercept")]
        est = {"alpha": alpha_d, "gamma": post["beta"][..., D.i_gamma], "tau": post["tau"], "ape_existing": ex, "ape_population": pop}
        diag = {k: {"rhat": float(dg.rhat(v)), "ess_bulk": float(dg.ess_bulk(v)), "ess_tail": float(dg.ess_tail(v))}
                for k, v in est.items()}
        gate = all(np.isfinite(d["rhat"]) and np.isfinite(d["ess_bulk"]) and d["rhat"] <= 1.01 and d["ess_bulk"] >= 400
                   for d in diag.values())                    # non-finite diagnostics fail the gate
        rec = {"dom": dom, "scenario": name, "rep": rep, "true": gamma, "mean": float(gam.mean()), "lo": float(lo), "hi": float(hi),
               "cover": bool(lo <= gamma <= hi), "excl0_pos": bool(lo > 0), "excl0_neg": bool(hi < 0),
               "rhat": diag["gamma"]["rhat"], "rhat_tau": diag["tau"]["rhat"],
               "ess_tau": diag["tau"]["ess_bulk"], "ess_gamma": diag["gamma"]["ess_bulk"],
               "conv_gate": bool(gate), "tau_median": float(np.median(post["tau"])),
               "HH": int((Y[:, 1:] * Y[:, :-1]).sum()), "H": int(Y.sum())}
        if kernel == "v3":
            rec["diagnostics"] = {k: {m: (x if np.isfinite(x) else None) for m, x in d.items()} for k, d in diag.items()}
            rec["mh_accept"] = float(post.get("mh_accept", float("nan")))
        return rec
    except Exception as exc:                                  # counted, never hidden
        return {"dom": dom, "scenario": name, "rep": rep, "failed": repr(exc)}


def cell_verdict(R, true, reps):
    """Full verdict for a locked cell (PREREG_v3.1): exactly `reps` unique successful replicates, every one passing the
    per-fit convergence gate, AND the three operating criteria. `operating_criteria_pass` is reported separately."""
    ok = [s for s in R if "failed" not in s]
    ids = [s["rep"] for s in R]
    complete = len(R) == reps and sorted(ids) == list(range(reps)) and len(ok) == reps
    all_gate = bool(ok) and all(s.get("conv_gate") is True for s in ok)
    if ok:
        m = np.array([s["mean"] for s in ok]); bias = float(m.mean() - true)
        mcse = float(m.std(ddof=1) / np.sqrt(len(m))) if len(m) > 1 else float("nan")
        wrong = sum((s["excl0_pos"] and true <= 0) or (s["excl0_neg"] and true >= 0) for s in ok) / len(ok)
        cov = float(np.mean([s["cover"] for s in ok]))
        op = bool(cov >= 0.90 and abs(bias) < 2 * mcse and wrong <= 0.05)
    else:
        op = False
    return {"complete": bool(complete), "all_fits_pass_gate": all_gate, "operating_criteria_pass": op,
            "pass": bool(complete and all_gate and op)}


def _one_sbc(args):
    rep, kernel = args
    try:                                                      # the whole replicate: any failure is counted
        P = _panel("registry")
        rng = np.random.default_rng([7, rep])
        D0 = build_design(P, cre=True, check_rank=False)      # layout only (names, p)
        p = D0.X.shape[1]
        sd = np.array([2.5 if n == "intercept" else 1.0 for n in D0.names])
        beta = rng.normal(0, sd); tau = abs(rng.normal(0, 1.0))
        N = P["y"].shape[0]; a = rng.normal(0, tau, N)
        Y = np.zeros((N, T), int); Y[:, 0] = (rng.random(N) < 0.1).astype(int)
        for t in range(1, T):                                 # exact model likelihood for turns 2..6
            Dt = build_design(P, cre=True, y_override=Y, check_rank=False)   # mid-simulation history
            Xt = Dt.X.reshape(N, T - 1, p)[:, t - 1]
            Y[:, t] = (rng.random(N) < expit(Xt @ beta + a)).astype(int)
        try:
            D = build_design(P, cre=True, y_override=Y)              # fitted design: rank check enforced
        except ValueError:
            return {"rep": rep, "failed": "rank-deficient simulated data"}
        Wb, Sb, thin = SBC_SCHEDULE[kernel]
        post = gibbs(D, chains=1, warmup=Wb, draws=Sb, seed=rep + 10_000, kernel=kernel)
        th = slice(None, None, thin)
        gam = post["beta"][0, th, D.i_gamma]; taus = post["tau"][0, th]
        ex_true = float(np.mean(expit(D.X @ beta - D.X[:, D.i_gamma] * beta[D.i_gamma] + a[D.g] + beta[D.i_gamma])
                                - expit(D.X @ beta - D.X[:, D.i_gamma] * beta[D.i_gamma] + a[D.g])))
        sub = {k: post[k][:, th] for k in ("beta", "tau", "a")}       # draw arrays only (v3 adds scalar metadata)
        ex_post, _ = ape(D, sub, pop_reps=1)
        return {"rep": rep, "gamma": int(np.sum(gam < beta[D.i_gamma])), "tau": int(np.sum(taus < tau)),
                "ape_existing": int(np.sum(ex_post[0] < ex_true))}
    except Exception as exc:
        return {"rep": rep, "failed": repr(exc)}


def run(workers=10, reps=100, sbc_reps=200, log=print, kernel="v1"):
    jobs, alphas = [], {}
    for dom in ("registry", "clinical"):
        P = _panel(dom)
        for name, (g, tau, turn) in SCENARIOS.items():
            alphas[(dom, name)] = calibrate_alpha(P, g, tau, turn, PREV[dom])
            jobs += [(dom, name, r, alphas[(dom, name)], kernel) for r in range(reps)]
    log(f"simulation fits: {len(jobs)}")
    with ProcessPoolExecutor(workers) as ex:
        sims = list(ex.map(_one_sim, jobs, chunksize=4))
        sbc = list(ex.map(_one_sbc, [(r, kernel) for r in range(sbc_reps)], chunksize=2))
    summary = {}
    for dom in ("registry", "clinical"):
        for name in SCENARIOS:
            R = [s for s in sims if s["dom"] == dom and s["scenario"] == name]
            ok = [s for s in R if "failed" not in s]
            true = SCENARIOS[name][0]
            if not ok:                                                # every fit failed: report, never crash
                summary[f"{dom}/{name}"] = {"reps": len(R), "failed": len(R), "alpha": alphas[(dom, name)],
                                            **({"complete": False, "all_fits_pass_gate": False, "operating_criteria_pass": False,
                                                "pass": False} if dom == "registry" and name[:3] in ("i_d", "ii_", "iii", "iv_") else {})}
                continue
            m = np.array([s["mean"] for s in ok])
            bias = float(m.mean() - true); mcse = float(m.std(ddof=1) / np.sqrt(len(m)))
            wrong = sum((s["excl0_pos"] and true <= 0) or (s["excl0_neg"] and true >= 0) for s in ok) / len(ok)
            cov = float(np.mean([s["cover"] for s in ok]))
            res = {"reps": len(R), "failed": len(R) - len(ok), "alpha": alphas[(dom, name)], "coverage": cov, "bias": bias,
                   "mcse": mcse, "wrong_or_false_exclusion_rate": float(wrong),
                   "mean_width": float(np.mean([s["hi"] - s["lo"] for s in ok])),
                   "frac_rhat_le_1.01": float(np.mean([s["rhat"] <= 1.01 for s in ok])),
                   **({"frac_conv_gate": float(np.mean([s["conv_gate"] for s in ok])),
                       "frac_rhat_tau_le_1.01": float(np.mean([s["rhat_tau"] <= 1.01 for s in ok])),
                       "median_ess_tau": float(np.median([s["ess_tau"] for s in ok])),
                       "median_tau_hat": float(np.median([s["tau_median"] for s in ok]))} if ok and "conv_gate" in ok[0] else {}),
                   "mean_HH": float(np.mean([s["HH"] for s in ok])), "mean_H": float(np.mean([s["H"] for s in ok]))}
            if dom == "registry" and name[:3] in ("i_d", "ii_", "iii", "iv_"):
                res.update(cell_verdict(R, true, reps))              # full verdict; operating criteria reported separately
            summary[f"{dom}/{name}"] = res
    sbc_out = {}
    sbc_failed = sum("failed" in s for s in sbc)
    sbc = [s for s in sbc if "failed" not in s]
    for k in ("gamma", "tau", "ape_existing"):
        ranks = np.array([s[k] for s in sbc])
        hist = np.bincount(np.minimum(ranks * 10 // 100, 9), minlength=10)
        sbc_out[k] = {"hist10": hist.tolist(), "chi2_p": float(chisquare(hist).pvalue)}
    return {"kernel": kernel, "schedule": SCHEDULE[kernel], "gate_pop_reps": GATE_POP_REPS[kernel],
            "sbc_schedule": SBC_SCHEDULE[kernel],
            "validation_pass": bool(all(summary[f"registry/{n}"]["pass"] for n in SCENARIOS if n[:3] in ("i_d", "ii_", "iii", "iv_"))),
            "scenarios": summary, "sbc": sbc_out, "sbc_reps": sbc_reps, "sbc_failed": sbc_failed, "sims": sims}
