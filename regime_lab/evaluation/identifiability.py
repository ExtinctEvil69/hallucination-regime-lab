"""Identifiability map for H2 (synthetic, exploratory).

Implements the identifiability-map protocol. Revision 3 is locked; revision 4 is required before execution and
fixes the kernel, schedule, seeds and B-minus-A SE estimator. Plans are fictional `make_dossier` plans
(ids 100000-101999, n_turns=12). Every fit is an immutable shard bound to the protocol hash and its full job
identity, and summaries are rebuilt only from the exact expected identity set. Every promise fails closed:
deadline, identity, completeness.
"""
from __future__ import annotations

import hashlib
import json
import math
import multiprocessing as mp
import time
from itertools import product
from pathlib import Path

import numpy as np
from scipy.special import expit

from ..data.dossiers import make_dossier
from ..models import diagnostics as dg
from ..util import exclusive_write_json
from .dynamic_logit import ape, build_design, gibbs

# ------------------------------------------------------------------ locked specification (set by protocol rev. 4)
SPEC = {"protocol": "results/exploratory_h2/PROTOCOL_identifiability_rev4.md",
        "protocol_sha_file": "results/exploratory_h2/PROTOCOL_identifiability_rev4.sha256",
        "kernel": "v3", "schedule": (4, 1000, 8000), "pop_reps": 20, "max_hours": 12.0}
OUT = Path("results/identifiability")
SHARDS = OUT / "shards"

LEVELS = {"pi": (0.06, 0.15), "N": (500, 2000), "T": (6, 12), "gamma": (0.0, 1.0), "tau": (0.0, 1.5)}
CELLS = [dict(zip(LEVELS, v)) for v in product(*LEVELS.values())]          # lexicographic, canonical index 0..31
QEFF = {"lookup": 0.0, "prior_ref": 0.5, "ambiguous": 0.3, "missing": 1.2}
PLAN_IDS = range(100000, 102000)
REPS = 100
TOL, TOL_SENS = 0.10, (0.05, 0.20)
ARM_CODE = {"grid": 0, "mechB": 1}                                          # explicit integer arm codes
ARM_B = {0: 0.0, 1: 1.0}                                                    # arm-B cell index -> gamma (pi .06, N 500, T 6, tau 1.5)
ARM_A_CELL = {k: CELLS.index({"pi": 0.06, "N": 500, "T": 6, "gamma": g, "tau": 1.5}) for k, g in ARM_B.items()}
ESTIMANDS = ("alpha", "gamma", "tau", "ape_existing", "ape_population")
BOOT = {"reps": 2000, "seed": [4049, 5]}
_PLANS = {}


def check_protocol(spec=None):
    spec = spec or SPEC
    p, h = Path(spec["protocol"]), Path(spec["protocol_sha_file"])
    if not p.exists() or not h.exists():
        raise SystemExit(f"locked protocol missing: {p} (revision 4 must be locked before execution)")
    want, got = h.read_text().split()[0], hashlib.sha256(p.read_bytes()).hexdigest()
    if got != want:
        raise SystemExit(f"locked protocol hash mismatch: {got} != {want}")
    return got


def spec_id(sha, spec=None):
    spec = spec or SPEC
    return {"protocol_sha256": sha, "kernel": spec["kernel"], "schedule": list(spec["schedule"]), "pop_reps": spec["pop_reps"]}


# ------------------------------------------------------------------ seeds (locked in rev. 4)
def data_seed(arm, cell, rep):
    return [4049, 1, cell, rep] if arm == "grid" else [4049, 2, cell, rep]


def fit_seed(arm, cell, rep):
    return int(np.random.SeedSequence([4049, 3, ARM_CODE[arm], cell, rep]).generate_state(1)[0])


def ape_seed(arm, cell, rep):
    return [4049, 4, ARM_CODE[arm], cell, rep]


# ------------------------------------------------------------------ plans and simulation
def plans():
    """(2000, 12) arrays of design variables from fictional generated plans (cached per process)."""
    if not _PLANS:
        rows = {"qtype": [], "evidence": [], "distractor": [], "entity": [], "fieldi": []}
        for i in PLAN_IDS:
            vis, gold = make_dossier(i, "registry", 2026, "v2", n_turns=12)
            rows["qtype"].append([t["qtype"] for t in vis["turns"]])
            rows["evidence"].append([t["covariates"]["evidence"] for t in vis["turns"]])
            rows["distractor"].append([t["covariates"]["distractor"] for t in vis["turns"]])
            rows["entity"].append([t["entity"] for t in gold["turns"]])
            rows["fieldi"].append([t["field_index"] for t in gold["turns"]])
        _PLANS.update({k: np.array(v, dtype=float if k in ("evidence", "distractor") else None) for k, v in rows.items()})
    return _PLANS


def panel(N, T):
    """Nested sub-panel: first N plans, first T turns."""
    return {k: v[:N, :T] for k, v in plans().items()}


def simulate(P, alpha, gamma, tau, rng, init="A", alpha1=None):
    N, T = P["qtype"].shape
    q = np.vectorize(QEFF.get)(P["qtype"]).astype(float)
    d = rng.normal(0, tau, N) if tau > 0 else np.zeros(N)
    Y = np.zeros((N, T), int)
    for t in range(T):
        if t == 0 and init == "B":
            eta = alpha1 + q[:, 0]                               # turn 1 without dossier difficulty
        else:
            eta = alpha + q[:, t] + d + (gamma * Y[:, t - 1] if t else 0.0)
        Y[:, t] = (rng.random(N) < expit(eta)).astype(int)
    return Y, d, q


def calibrate_alpha(ci):
    """Locked: bisection on [-12, 4], 40 steps; each probe averages 10 datasets, seeds [4049, 0, ci, k]."""
    c = CELLS[ci]
    P = panel(c["N"], c["T"])
    lo, hi = -12.0, 4.0
    for _ in range(40):
        mid = (lo + hi) / 2
        prev = np.mean([simulate(P, mid, c["gamma"], c["tau"], np.random.default_rng([4049, 0, ci, k]))[0].mean()
                        for k in range(10)])
        lo, hi = (mid, hi) if prev < c["pi"] else (lo, mid)
    return (lo + hi) / 2


def calibrate_alpha1(r_A, P):
    """Locked arm-B rule: solve mean_i expit(alpha1 + q(qtype_i1)) = r_A over the N=500 first-turn plans."""
    q1 = np.vectorize(QEFF.get)(P["qtype"][:, 0]).astype(float)
    lo, hi = -12.0, 4.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if expit(mid + q1).mean() < r_A else (lo, mid)
    a1 = (lo + hi) / 2
    return a1, float(expit(a1 + q1).mean())


# ------------------------------------------------------------------ jobs, identities, shards
def shard_path(arm, cell, rep, shards=None):
    return (shards or SHARDS) / f"{arm}_{cell}_{rep}.json"


def make_job(arm, cell, rep, alpha, sid, deadline, alpha1=None):
    cfg = CELLS[cell] if arm == "grid" else {"pi": 0.06, "N": 500, "T": 6, "gamma": ARM_B[cell], "tau": 1.5}
    return {"arm": arm, "cell": cell, "rep": rep, "cfg": cfg, "alpha": alpha, "alpha1": alpha1,
            "data_seed": data_seed(arm, cell, rep), "fit_seed": fit_seed(arm, cell, rep), "ape_seed": ape_seed(arm, cell, rep),
            "spec": sid, "deadline": deadline}


IDENTITY_KEYS = ("arm", "cell", "rep", "cfg", "alpha", "alpha1", "data_seed", "fit_seed", "ape_seed", "spec")


def identity(job):
    return {k: job[k] for k in IDENTITY_KEYS}


def check_shard(rec, job, path):
    """Fail closed unless the shard body matches the expected job identity and its filename."""
    exp = identity(job)
    got = {k: rec.get(k) for k in IDENTITY_KEYS}
    if json.loads(json.dumps(got)) != json.loads(json.dumps(exp)):
        raise ValueError(f"shard identity mismatch: {path}")
    if path.name != shard_path(rec["arm"], rec["cell"], rec["rep"]).name:
        raise ValueError(f"shard filename/body mismatch: {path}")


def fit_one(job, shards=None):
    shards = Path(shards or job.get("shards_dir") or SHARDS)          # shards_dir: test-only, not identity
    arm, cell, rep, cfg = job["arm"], job["cell"], job["rep"], job["cfg"]
    path = shard_path(arm, cell, rep, shards)
    if path.exists():                                                 # resume: validate, never refit or overwrite
        check_shard(json.load(open(path)), job, path)
        return {"status": "exists", "path": str(path)}
    t0 = time.time()
    rec = identity(job)
    try:
        P = panel(cfg["N"], cfg["T"])
        Y, d, q = simulate(P, job["alpha"], cfg["gamma"], cfg["tau"], np.random.default_rng(job["data_seed"]),
                           init="B" if arm == "mechB" else "A", alpha1=job["alpha1"])
        rec.update({"H": int(Y.sum()), "H1": int(Y[:, 0].sum()), "HH": int((Y[:, 1:] * Y[:, :-1]).sum()),
                    "prevalence": float(Y.mean()), "n_dossiers": int(Y.shape[0])})
        eta0 = job["alpha"] + q[:, 1:] + d[:, None]                  # true linear predictor without gamma, turns 2..T
        rec["ape_true"] = float((expit(eta0 + cfg["gamma"]) - expit(eta0)).mean())
        D = build_design(P, cre=True, y_override=Y)
        C, W, S = job["spec"]["schedule"]
        post = gibbs(D, chains=C, warmup=W, draws=S, seed=job["fit_seed"], kernel=job["spec"]["kernel"])
        ex, pop = ape(D, post, pop_reps=job["spec"]["pop_reps"], seed=job["ape_seed"])
        draws = {"alpha": post["beta"][..., D.names.index("intercept")], "gamma": post["beta"][..., D.i_gamma],
                 "tau": post["tau"], "ape_existing": ex, "ape_population": pop}
        diag = {}
        for k, v in draws.items():
            vals = {"rhat": float(dg.rhat(v)), "ess_bulk": float(dg.ess_bulk(v)), "ess_tail": float(dg.ess_tail(v))}
            diag[k] = {m: (x if math.isfinite(x) else None) for m, x in vals.items()}
        gate = all(x["rhat"] is not None and x["ess_bulk"] is not None and x["rhat"] <= 1.01 and x["ess_bulk"] >= 400
                   for x in diag.values())
        gam = draws["gamma"].ravel()
        lo, hi = np.quantile(gam, [.025, .975])
        rec.update({"failed": None, "gamma_mean": float(gam.mean()), "gamma_lo": float(lo), "gamma_hi": float(hi),
                    "cover": bool(lo <= cfg["gamma"] <= hi), "excl0_pos": bool(lo > 0), "excl0_neg": bool(hi < 0),
                    "tau_median": float(np.median(post["tau"])), "ape_existing_mean": float(ex.mean()),
                    "diagnostics": diag, "conv_gate": bool(gate), "p": int(D.X.shape[1])})
    except Exception as exc:                                         # counted, never dropped, no retries
        rec.update({"failed": repr(exc), "conv_gate": False})
    rec["seconds"] = round(time.time() - t0, 1)
    if time.time() > job["deadline"]:                                 # never publish after the hard stop
        return {"status": "late", "path": str(path)}
    exclusive_write_json(path, rec)
    return {"status": "failed" if rec["failed"] else "done", "path": str(path)}


# ------------------------------------------------------------------ execution: bounded waves with a hard stop
def run_waves(fn, waves, workers, deadline, log=print):
    """Run each wave to completion before the next. At the deadline, workers are terminated (not awaited).
    Returns (completed, results_per_wave)."""
    ctx = mp.get_context("spawn")
    pool = ctx.Pool(workers)
    out = []
    try:
        for i, wave in enumerate(waves):
            remaining = deadline - time.time()
            if remaining <= 0:
                log(f"HARD STOP before wave {i}")
                return False, out
            res = pool.map_async(fn, wave, chunksize=1)
            try:
                out.append(res.get(timeout=remaining))
            except mp.TimeoutError:
                log(f"HARD STOP during wave {i}; terminating workers")
                return False, out
            log(f"wave {i + 1}/{len(waves)} finished")
        return True, out
    finally:
        pool.terminate()
        pool.join()


def grid_waves(cal, sid, deadline):
    """Replicate-major waves: wave r holds replicate r of every cell, in canonical cell order."""
    return [[make_job("grid", ci, r, cal["cells"][ci]["alpha"], sid, deadline) for ci in range(len(CELLS))]
            for r in range(REPS)]


def run(workers=10, hard_stop_h=None, log=print, spec=None):
    spec = spec or SPEC
    hard_stop_h = spec["max_hours"] if hard_stop_h is None else hard_stop_h
    if not 0 < hard_stop_h <= spec["max_hours"]:
        raise ValueError(f"hard stop must be in (0, {spec['max_hours']}] hours")
    sha = check_protocol(spec)
    sid = spec_id(sha, spec)
    SHARDS.mkdir(parents=True, exist_ok=True)
    t_start = time.time(); deadline = t_start + hard_stop_h * 3600
    cal_path = OUT / "calibration.json"
    if cal_path.exists():
        cal = json.load(open(cal_path))
        if cal.get("spec") != sid or [{k: c[k] for k in LEVELS} for c in cal.get("cells", [])] != CELLS:
            raise SystemExit("saved calibration does not match the locked protocol/spec/cells")
    else:
        ok, res = run_waves(calibrate_alpha, [list(range(len(CELLS)))], workers, deadline, log)
        if not ok:
            log("calibration incomplete at hard stop"); return
        cal = {"spec": sid, "cells": [{"index": i, **c, "alpha": a} for i, (c, a) in enumerate(zip(CELLS, res[0]))]}
        exclusive_write_json(cal_path, cal)
    waves = grid_waves(cal, sid, deadline)
    ok, _ = run_waves(fit_one, waves, workers, deadline, log)
    if not ok:
        log("grid incomplete; arm B not run"); return
    P500 = panel(500, 6)
    calB = {}
    for k, ci in ARM_A_CELL.items():
        recs = [json.load(open(shard_path("grid", ci, r))) for r in range(REPS)]
        r_A = sum(x["H1"] for x in recs) / (REPS * 500)
        a1, solved = calibrate_alpha1(r_A, P500)
        calB[str(k)] = {"arm_A_cell": ci, "r_A": r_A, "r_A_numerator": sum(x["H1"] for x in recs),
                        "r_A_denominator": REPS * 500, "alpha1": a1, "solved_mean": solved, "alpha": cal["cells"][ci]["alpha"]}
    calB_path = OUT / "calibration_armB.json"
    if calB_path.exists():
        saved = json.load(open(calB_path))
        if saved.get("spec") != sid or saved.get("cells") != calB:
            raise SystemExit("arm-B calibration differs from the saved record")
    else:
        exclusive_write_json(calB_path, {"spec": sid, "cells": calB})
    wavesB = [[make_job("mechB", k, r, calB[str(k)]["alpha"], sid, deadline, alpha1=calB[str(k)]["alpha1"]) for k in ARM_B]
              for r in range(REPS)]
    run_waves(fit_one, wavesB, workers, deadline, log)
    log(f"run finished in {(time.time() - t_start) / 3600:.2f} h")


# ------------------------------------------------------------------ summary
def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def _side(lo, hi, ok_lo=None, ok_hi=None):
    """'pass' if [lo,hi] lies entirely in the passing region, 'fail' if entirely outside, else 'unclear'."""
    if lo is None:
        return "unclear"
    if ok_lo is not None and ok_hi is not None:
        if lo >= ok_lo and hi <= ok_hi:
            return "pass"
        return "fail" if (lo > ok_hi or hi < ok_lo) else "unclear"
    if ok_lo is not None:
        return "pass" if lo >= ok_lo else "fail" if hi < ok_lo else "unclear"
    return "pass" if hi <= ok_hi else "fail" if lo > ok_hi else "unclear"


def _metrics(ok, true_gamma):
    """Operating characteristics over successful fits (used for cells and inside the bootstrap)."""
    m = np.array([r["gamma_mean"] for r in ok])
    return {"bias": float(m.mean() - true_gamma), "coverage": float(np.mean([r["cover"] for r in ok])),
            "wrong_or_false_exclusion": float(np.mean([(r["excl0_pos"] and true_gamma <= 0) or (r["excl0_neg"] and true_gamma >= 0)
                                                       for r in ok])),
            "mean_width": float(np.mean([r["gamma_hi"] - r["gamma_lo"] for r in ok])),
            "ape_bias": float(np.mean([r["ape_existing_mean"] - r["ape_true"] for r in ok]))}


def summarize_cell(recs, true_gamma, target_pi=None):
    n_done = len(recs)
    ok = [r for r in recs if not r.get("failed")]
    out = {"n_done": n_done, "n_success": len(ok), "n_failed": n_done - len(ok),
           "completed_reps": sorted(r["rep"] for r in recs)}
    if ok:
        mt = _metrics(ok, true_gamma)
        m = np.array([r["gamma_mean"] for r in ok]); apeb = np.array([r["ape_existing_mean"] - r["ape_true"] for r in ok])
        cov_k = sum(r["cover"] for r in ok)
        wrong_k = round(mt["wrong_or_false_exclusion"] * len(ok))
        out.update(mt)
        out.update({"bias_se": float(m.std(ddof=1) / np.sqrt(len(m))) if len(m) > 1 else None,
                    "rmse": float(np.sqrt(np.mean((m - true_gamma) ** 2))),
                    "coverage_wilson": wilson(cov_k, len(ok)), "wrong_wilson": wilson(wrong_k, len(ok)),
                    "ape_bias_se": float(apeb.std(ddof=1) / np.sqrt(len(apeb))) if len(apeb) > 1 else None,
                    "median_tau_hat": float(np.median([r["tau_median"] for r in ok]))})
        est = {}
        for k in ESTIMANDS:
            rh = [r["diagnostics"][k]["rhat"] for r in ok]
            eb = [r["diagnostics"][k]["ess_bulk"] for r in ok]
            et = [r["diagnostics"][k]["ess_tail"] for r in ok]
            k_rh = sum(x is not None and x <= 1.01 for x in rh); k_eb = sum(x is not None and x >= 400 for x in eb)
            dfn_b = [x for x in eb if x is not None]; dfn_t = [x for x in et if x is not None]
            est[k] = {"frac_rhat_ok": k_rh / len(ok), "rhat_ok_wilson": wilson(k_rh, len(ok)),
                      "frac_ess_bulk_ok": k_eb / len(ok), "ess_bulk_ok_wilson": wilson(k_eb, len(ok)),
                      "median_ess_bulk": float(np.median(dfn_b)) if dfn_b else None, "undefined_ess_bulk": len(eb) - len(dfn_b),
                      "median_ess_tail": float(np.median(dfn_t)) if dfn_t else None, "undefined_ess_tail": len(et) - len(dfn_t),
                      "undefined_rhat": sum(x is None for x in rh)}
        out["per_estimand"] = est
    gate_k = sum(bool(r.get("conv_gate")) for r in recs)               # failed fits count as not passing
    out["gate_fraction"] = gate_k / n_done if n_done else None
    out["gate_wilson"] = wilson(gate_k, n_done)
    for key in ("H", "H1", "HH"):
        vals = [r[key] for r in recs if key in r]
        out[f"mean_{key}"] = float(np.mean(vals)) if vals else None
    if recs and target_pi is not None:
        prev = [r["prevalence"] for r in recs if "prevalence" in r]
        if prev:
            ach = float(np.mean(prev))
            out["achieved_prevalence"] = ach
            out["prevalence_flag"] = bool(abs(ach - target_pi) / target_pi > 0.10)
    out["labels"] = {f"tol_{t}": label(out, t) for t in (TOL,) + TOL_SENS}
    out["label"] = out["labels"][f"tol_{TOL}"]
    return out


def label(s, tol):
    if s["n_done"] < REPS or s["n_failed"] > 0.05 * s["n_done"] or not s["n_success"] or s.get("bias_se") is None:
        return "incomplete"
    b, se = s["bias"], s["bias_se"]
    sides = [_side(b - 1.96 * se, b + 1.96 * se, -tol, tol),
             _side(*s["coverage_wilson"], ok_lo=0.90),
             _side(*s["wrong_wilson"], ok_hi=0.05),
             _side(*s["gate_wilson"], ok_lo=0.90)]
    if all(x == "pass" for x in sides):
        return "informative"
    if any(x == "fail" for x in sides):
        return "not informative"
    return "indeterminate"


def b_minus_a(A, B, gamma):
    """B-minus-A differences with bootstrap SEs. A and B replicates are independent given the realised alpha1, so each
    arm is resampled independently (fixed seed). The SE is conditional on alpha1; the sampling variability of
    r_A (and so alpha1) is reported separately from a bootstrap of arm-A turn-1 counts."""
    okA = [r for r in A if not r.get("failed")]; okB = [r for r in B if not r.get("failed")]
    keys = ("bias", "coverage", "wrong_or_false_exclusion", "mean_width", "ape_bias", "gate_fraction", "mean_H", "mean_H1", "mean_HH")
    if not okA or not okB:
        return {"available": False}

    def stats(R):
        ok = [r for r in R if not r.get("failed")]
        s = _metrics(ok, gamma) if ok else {}
        s["gate_fraction"] = float(np.mean([bool(r.get("conv_gate")) for r in R]))
        for k in ("H", "H1", "HH"):
            s[f"mean_{k}"] = float(np.mean([r[k] for r in R if k in r]))
        return s

    point = {k: stats(B)[k] - stats(A)[k] for k in keys}
    rng = np.random.default_rng(BOOT["seed"] + [int(gamma)])
    draws = {k: [] for k in keys}
    for _ in range(BOOT["reps"]):
        Ab = [A[i] for i in rng.integers(0, len(A), len(A))]; Bb = [B[i] for i in rng.integers(0, len(B), len(B))]
        if not any(not r.get("failed") for r in Ab) or not any(not r.get("failed") for r in Bb):
            continue
        sa, sb = stats(Ab), stats(Bb)
        for k in keys:
            draws[k].append(sb[k] - sa[k])
    h1 = np.array([r["H1"] for r in A if "H1" in r], float); nd = A[0].get("n_dossiers", 500)
    rA_boot = [rng.choice(h1, h1.size).sum() / (h1.size * nd) for _ in range(BOOT["reps"])]
    return {"available": True, "point": point, "se": {k: float(np.std(v, ddof=1)) if len(v) > 1 else None for k, v in draws.items()},
            "boot_reps_used": len(draws["bias"]), "r_A_se": float(np.std(rA_boot, ddof=1)),
            "n_failed": {"A": len(A) - len(okA), "B": len(B) - len(okB)},
            "note": "SEs conditional on the realised alpha1; independent-arm bootstrap; failed fits excluded within "
                    "each resample for OC metrics and counted as not passing for gate_fraction."}


def expected_jobs(sid):
    """The exact expected identity set (for summary). Requires the saved calibrations."""
    cal = json.load(open(OUT / "calibration.json"))
    if cal.get("spec") != sid:
        raise ValueError("calibration spec mismatch")
    jobs = {}
    for r in range(REPS):
        for ci in range(len(CELLS)):
            j = make_job("grid", ci, r, cal["cells"][ci]["alpha"], sid, 0)
            jobs[shard_path("grid", ci, r).name] = j
    cb = OUT / "calibration_armB.json"
    if cb.exists():
        calB = json.load(open(cb))
        if calB.get("spec") != sid:
            raise ValueError("arm-B calibration spec mismatch")
        for r in range(REPS):
            for k in ARM_B:
                c = calB["cells"][str(k)]
                jobs[shard_path("mechB", k, r).name] = make_job("mechB", k, r, c["alpha"], sid, 0, alpha1=c["alpha1"])
    return jobs


def load_shards(sid):
    """Validate every file in the shard directory against the expected identities. Unexpected, mismatched or
    duplicate shards raise; missing expected shards are reported (cells become incomplete)."""
    jobs = expected_jobs(sid)
    recs, seen = {}, set()
    for p in sorted(SHARDS.iterdir()):
        if p.name not in jobs:
            raise ValueError(f"unexpected file in shard directory: {p.name}")
        rec = json.load(open(p))
        check_shard(rec, jobs[p.name], p)
        key = (rec["arm"], rec["cell"], rec["rep"])
        if key in seen:
            raise ValueError(f"duplicate shard identity: {key}")
        seen.add(key); recs[p.name] = rec
    missing = sorted(set(jobs) - set(recs))
    return recs, missing


def summarize(log=print, spec=None):
    sha = check_protocol(spec)
    sid = spec_id(sha, spec)
    recs, missing = load_shards(sid)
    R = list(recs.values())
    grid = []
    for ci, c in enumerate(CELLS):
        cell = [r for r in R if r["arm"] == "grid" and r["cell"] == ci]
        grid.append({"index": ci, **c, **summarize_cell(cell, c["gamma"], c["pi"])})
    arm = {}
    cbp = OUT / "calibration_armB.json"
    calB = json.load(open(cbp))["cells"] if cbp.exists() else {}
    for k, g in ARM_B.items():
        A = [r for r in R if r["arm"] == "grid" and r["cell"] == ARM_A_CELL[k]]
        B = [r for r in R if r["arm"] == "mechB" and r["cell"] == k]
        h1B = sum(r["H1"] for r in B if "H1" in r); denB = sum(r.get("n_dossiers", 500) for r in B if "H1" in r)
        arm[str(k)] = {"gamma": g, "A": summarize_cell(A, g), "B": summarize_cell(B, g), "B_minus_A": b_minus_a(A, B, g),
                       "calibration": calB.get(str(k)),
                       "achieved_turn1_rate_B": {"numerator": h1B, "denominator": denB, "rate": h1B / denB if denB else None},
                       "complete": {"A": len(A), "B": len(B)}}
    out = {"spec": sid, "synthetic": True, "exploratory": True, "real_data_authorized": False,
           "n_shards": len(R), "n_expected": len(R) + len(missing), "missing": missing,
           "complete": not missing, "grid": grid, "mechanistic_arm": arm,
           "note": "Descriptive labels for a bounded synthetic map; not a general identifiability result and not "
                   "authorisation to analyse collected data. Incomplete cells carry the 'incomplete' label only."}
    dest = OUT / f"summary_{time.strftime('%Y%m%dT%H%M%S')}.json"
    exclusive_write_json(dest, out)
    log(f"summary written: {dest}")
    return out
