"""Pre-registered kernel checks for amendment v2 of the H2 hierarchical dynamic logit (PREREG_v2.md).

  python3 kernel_checks_h2.py [--workers 8]
Writes results/exploratory_h2/v2_kernel_checks.json. Prints PASS/FAIL per check.
"""
import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.special import expit
from scipy.stats import kstest

from regime_lab.evaluation.dynamic_logit import Design, gibbs, prior_sds, sample_tau_centred
from regime_lab.evaluation.dynamic_reference import reference_posterior
from regime_lab.models import diagnostics as dg
from regime_lab.util import exclusive_write_json

KERNELS = ("v2", "v1")
PANELS = {"tau0_gamma0": (0.0, 0.0), "tau0.3_gamma0": (0.0, 0.3), "tau1_gamma1": (1.0, 1.0), "tau1.5_gamma0": (0.0, 1.5)}


def gig_check():
    out = {}
    for s2, N in ((0.5, 40), (40.0, 40), (300.0, 499)):
        rng = np.random.default_rng([11, N, int(s2 * 10)])
        x = np.array([sample_tau_centred(s2, N, 1.0, rng) for _ in range(20_000)])
        grid = np.linspace(1e-4, 6, 200_001)
        logd = -N * np.log(grid) - s2 / (2 * grid ** 2) - grid ** 2 / 2
        d = np.exp(logd - logd.max())
        cdf = cumulative_trapezoid(d, grid, initial=0); cdf /= cdf[-1]
        p = float(kstest(x, lambda v: np.interp(v, grid, cdf)).pvalue)
        out[f"sum_a2={s2},N={N}"] = {"ks_p": p, "pass": p > 0.01}
    return out


def small_panel(gamma, tau, seed, N=80):
    rng = np.random.default_rng([31, seed])
    x1 = rng.normal(size=(N, 6)); a = rng.normal(0, tau, N) if tau > 0 else np.zeros(N)
    Y = np.zeros((N, 6), int)
    for t in range(6):
        eta = -1.2 + 0.6 * x1[:, t] + a + (gamma * Y[:, t - 1] if t else 0.0)
        Y[:, t] = rng.random(N) < expit(eta)
    X = np.stack([np.ones(N * 5), Y[:, :-1].ravel().astype(float), x1[:, 1:].ravel()], 1)
    return Design(y=Y[:, 1:].ravel().astype(float), X=X, names=["intercept", "y_prev", "x1"], g=np.repeat(np.arange(N), 5),
                  turn=np.tile(np.arange(2, 7), N), qtype=np.array(["lookup"] * (N * 5)), Y=Y, excluded=0, i_gamma=1)


def _stat(draws_cs):
    """mean, sd, MCSE(mean), MCSE(sd) from (C, S) draws."""
    x = np.asarray(draws_cs)
    ess = float(dg.ess_bulk(x)); sd = float(x.std())
    return float(x.mean()), sd, sd / np.sqrt(ess), sd / np.sqrt(2 * ess), ess


def ref_check(args):
    name, kernels = args if isinstance(args, tuple) else (args, KERNELS)
    gamma, tau = PANELS[name]
    D = small_panel(gamma, tau, list(PANELS).index(name))
    ref = reference_posterior(D.X, D.y, D.g, prior_sds(D.names), iters=160_000, burn=20_000, seed=5)
    res = {"accept_ref": ref["accept"]}
    for kern in kernels:
        post = gibbs(D, chains=4, warmup=1000, draws=5000, seed=3, kernel=kern)
        res[kern] = {}
        for par, gdraw, rdraw in (("alpha", post["beta"][..., 0], ref["beta"][:, 0]), ("gamma", post["beta"][..., 1], ref["beta"][:, 1]),
                                  ("tau", post["tau"], ref["tau"])):
            gm, gs, gmc, gsc, gess = _stat(gdraw)
            rm, rs, rmc, rsc, ress = _stat(rdraw.reshape(4, -1))
            zm = (gm - rm) / np.hypot(gmc, rmc); zs = (gs - rs) / np.hypot(gsc, rsc)
            res[kern][par] = {"gibbs_mean": gm, "ref_mean": rm, "z_mean": zm, "gibbs_sd": gs, "ref_sd": rs, "z_sd": zs,
                              "gibbs_ess": gess, "ref_ess": ress, "rhat": float(dg.rhat(gdraw)),
                              "pass": bool(abs(zm) < 4 and abs(zs) < 4)}
    return name, res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--kernel", default="v2", choices=("v2", "v3"))
    ap.add_argument("--out", default=None); a = ap.parse_args()
    a.out = a.out or f"results/exploratory_h2/{a.kernel}_kernel_checks.json"
    KERNELS = (a.kernel,) if a.kernel == "v3" else ("v2", "v1")
    if __import__("os").path.exists(a.out):
        raise SystemExit(f"refusing to overwrite {a.out}")
    t0 = time.time()
    out = {"gig": gig_check()}
    with ProcessPoolExecutor(a.workers) as ex:
        out["reference"] = dict(ex.map(ref_check, [(n, KERNELS) for n in PANELS]))
    out["pass_gig"] = all(v["pass"] for v in out["gig"].values())
    out["kernel"] = a.kernel
    out[f"pass_reference_{a.kernel}"] = all(r[a.kernel][p]["pass"] for r in out["reference"].values() for p in ("alpha", "gamma", "tau"))
    exclusive_write_json(a.out, out)
    print("GIG:", {k: round(v["ks_p"], 3) for k, v in out["gig"].items()}, "PASS" if out["pass_gig"] else "FAIL")
    for n, r in out["reference"].items():
        for kern in KERNELS:
            print(f"{n:15s} {kern} " + "  ".join(f"{p}: {r[kern][p]['gibbs_mean']:+.3f} vs {r[kern][p]['ref_mean']:+.3f} "
                  f"(z {r[kern][p]['z_mean']:+.1f}, sd-z {r[kern][p]['z_sd']:+.1f}, ess {r[kern][p]['gibbs_ess']:.0f})" for p in ("alpha", "gamma", "tau")))
    print(f"reference {a.kernel}:", "PASS" if out[f"pass_reference_{a.kernel}"] else "FAIL", f"| minutes {(time.time() - t0) / 60:.1f}")
