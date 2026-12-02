"""Exploratory H2 analysis: hierarchical dynamic logit (state dependence vs dossier difficulty).

    logit P(y_nt = 1) = x_nt' beta + gamma * y_n,t-1 + a_n,    a_n ~ N(0, tau^2),   t = 2..6

with Wooldridge correlated-random-effects terms (y_n1 and dossier means of time-varying regressors) in x.
gamma is the *conditional association* between the previous H label and the current H probability after
modelled adjustment; it is not a causal effect. Inference: Polya-Gamma Gibbs with a centred a-update and an
exact non-centred truncated-normal tau-update (half-normal prior). The specification is pre-registered in
the project's consultation record; see README.
"""
from __future__ import annotations

import glob
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.special import expit, log_expit
from scipy.sparse import csr_matrix
from scipy.stats import geninvgauss, truncnorm

from ..models import diagnostics as dg
from ..models.polyagamma import sample_pg1
from ..util import read_json

QTYPES = ("prior_ref", "ambiguous", "missing")          # reference level: lookup
T = 6


# ------------------------------------------------------------------ design
@dataclass
class Design:
    y: np.ndarray            # (n_obs,) outcomes for turns 2..6
    X: np.ndarray            # (n_obs, p)
    names: list
    g: np.ndarray            # (n_obs,) dossier index
    turn: np.ndarray         # (n_obs,) 2..6
    qtype: np.ndarray        # (n_obs,) str
    Y: np.ndarray            # (N, 6) full label matrix (0/1)
    excluded: int            # dossiers excluded for P labels
    i_gamma: int = 1
    raw_parts: dict = field(default_factory=dict)


def _std(v):
    s = v.std()
    return (v - v.mean()) / s if s > 0 else v * 0.0


def load_panel(run_dir):
    """Per-dossier design arrays (T=6) and labels from a collected run (design variables only)."""
    d = Path(run_dir)
    rows, excluded = [], 0
    for p in sorted(glob.glob(str(d / "grades" / "*.json")), key=lambda x: int(Path(x).stem)):
        did = int(Path(p).stem)
        labs = [x["label"] for x in read_json(p)["labels"]]
        if "P" in labs:
            excluded += 1
            continue
        raw = read_json(d / "raw" / f"{did}.json"); gold = read_json(d / "gold" / f"{did}.json")
        rows.append({"y": np.array([l == "H" for l in labs], int),
                     "qtype": np.array([t["qtype"] for t in raw["turns"]]),
                     "evidence": np.array([t["covariates"]["evidence"] for t in raw["turns"]], float),
                     "distractor": np.array([t["covariates"]["distractor"] for t in raw["turns"]], float),
                     "entity": np.array([t["entity"] for t in gold["turns"]]),
                     "fieldi": np.array([t["field_index"] for t in gold["turns"]])})
    P = {k: np.stack([r[k] for r in rows]) for k in rows[0]}
    P["excluded"] = excluded
    return P


def build_design(P, cre=True, y_override=None, check_rank=True) -> Design:
    """Full-rank design for turns 2..T, T = number of label columns (6 for collected runs). `y_override` (N,T)
    replaces outcomes (simulation). For T = 6 the matrix is identical to the original 6-turn design."""
    Y = P["y"] if y_override is None else y_override
    N, T = Y.shape
    t_idx = np.arange(1, T)                                   # columns for turns 2..6
    cur = lambda a: a[:, t_idx]
    lag = lambda a: a[:, t_idx - 1]
    q = P["qtype"]
    cols = {"intercept": np.ones((N, T - 1)), "y_prev": lag(Y).astype(float)}
    for t in range(3, T + 1):
        cols[f"turn{t}"] = np.tile((np.arange(2, T + 1) == t).astype(float), (N, 1))
    for k in QTYPES:
        cols[f"q_{k}"] = cur((q == k).astype(float))
    cols["evidence"] = cur(P["evidence"])
    cols["distractor"] = cur(P["distractor"])
    for k in QTYPES:
        cols[f"lag_q_{k}"] = lag((q == k).astype(float))
    cols["lag_evidence"] = lag(P["evidence"])
    cols["lag_distractor"] = lag(P["distractor"])
    cols["same_entity"] = (P["entity"][:, 1:] == P["entity"][:, :-1]).astype(float)
    cols["same_field"] = (P["fieldi"][:, 1:] == P["fieldi"][:, :-1]).astype(float)
    tv = [k for k in cols if k not in ("intercept", "y_prev") and not k.startswith("turn")]
    if cre:
        cols["cre_y1"] = np.repeat(Y[:, :1].astype(float), T - 1, axis=1)
        for k in tv:
            m = cols[k].mean(1)
            if m.std() > 0:
                cols[f"cre_mean_{k}"] = np.repeat(_std(m)[:, None], T - 1, axis=1)
    for k in ("distractor", "lag_distractor"):
        cols[k] = _std(cols[k])
    names = list(cols)
    X = np.stack([cols[k].ravel() for k in names], 1)
    rank = np.linalg.matrix_rank(X) if check_rank else X.shape[1]
    if rank < X.shape[1]:
        raise ValueError(f"design is rank-deficient ({rank} < {X.shape[1]}): {names}")
    return Design(y=cur(Y).ravel().astype(float), X=X, names=names, g=np.repeat(np.arange(N), T - 1),
                  turn=np.tile(np.arange(2, T + 1), N), qtype=cur(q).ravel(), Y=Y.astype(int),
                  excluded=int(P.get("excluded", 0)), i_gamma=names.index("y_prev"))


# ------------------------------------------------------------------ sampler
def prior_sds(names, gamma_sd=1.0, alpha_sd=2.5, other_sd=1.0):
    return np.array([alpha_sd if n == "intercept" else gamma_sd if n == "y_prev" else other_sd for n in names])


def sample_tau_centred(sum_a2, N, tau_scale, rng):
    """tau | a under a ~ N(0, tau^2) iid (N of them), tau ~ HalfNormal(tau_scale).
    u = tau^2 ~ GIG(lambda = -(N-1)/2, chi = sum a^2, psi = 1/tau_scale^2)."""
    lam, chi, psi = -(N - 1) / 2.0, max(float(sum_a2), 1e-300), 1.0 / tau_scale ** 2
    u = geninvgauss.rvs(lam, np.sqrt(chi * psi), random_state=rng) * np.sqrt(chi / psi)
    return float(np.sqrt(u))


def gibbs(D: Design, gamma_sd=1.0, tau_scale=1.0, chains=4, warmup=1000, draws=1000, seed=0, random_effect=True,
          kernel="v1"):
    """kernel "v1": sequential beta | a, a | beta, non-centred tau (failed validation; kept for provenance).
    kernel "v2" (amendment v2): joint (beta, a) | omega, tau; centred tau | a (GIG); non-centred tau | eta."""
    if kernel == "v2":
        return _gibbs_v2(D, gamma_sd, tau_scale, chains, warmup, draws, seed, random_effect)
    if kernel == "v3":
        if not random_effect:
            raise ValueError("kernel v3 is defined for the random-effect model only")
        return _gibbs_v3(D, gamma_sd, tau_scale, chains, warmup, draws, seed)
    if kernel != "v1":
        raise ValueError(f"unknown kernel {kernel!r}")
    X, y, g = D.X, D.y, D.g
    n, p = X.shape
    N = int(g.max()) + 1
    kappa = y - 0.5
    lam = 1.0 / prior_sds(D.names, gamma_sd) ** 2
    out = {k: [] for k in ("beta", "tau", "a")}
    for c in range(chains):
        rng = np.random.default_rng([seed, c])
        beta = rng.normal(0, 0.5, p)
        tau = abs(rng.normal(0, tau_scale)) + 1e-3 if random_effect else 0.0
        a = rng.normal(0, tau, N) if random_effect else np.zeros(N)
        B, Tt, A = [], [], []
        for it in range(warmup + draws):
            xb = X @ beta
            w = sample_pg1(xb + a[g], rng)
            # beta | w, a
            Pm = X.T @ (X * w[:, None]) + np.diag(lam)
            Lc = np.linalg.cholesky(Pm)
            rhs = X.T @ (kappa - w * a[g])
            mean = np.linalg.solve(Lc.T, np.linalg.solve(Lc, rhs))
            beta = mean + np.linalg.solve(Lc.T, rng.standard_normal(p))
            if random_effect:
                xb = X @ beta
                # a | w, beta, tau  (centred)
                prec = np.bincount(g, w, N) + 1.0 / tau ** 2
                m = np.bincount(g, kappa - w * xb, N) / prec
                a = m + rng.standard_normal(N) / np.sqrt(prec)
                # tau | eta, w, beta  (non-centred, exact truncated normal under HalfNormal(tau_scale))
                eta = a / tau
                ce = eta[g]
                pt = np.sum(w * ce * ce) + 1.0 / tau_scale ** 2
                mt = np.sum(ce * (kappa - w * xb)) / pt
                sd = 1.0 / np.sqrt(pt)
                tau = float(truncnorm.rvs((0 - mt) / sd, np.inf, loc=mt, scale=sd, random_state=rng))
                tau = max(tau, 1e-8)
                a = tau * eta
            if it >= warmup:
                B.append(beta.copy()); Tt.append(tau); A.append(a.copy())
        out["beta"].append(B); out["tau"].append(Tt); out["a"].append(A)
    return {k: np.array(v) for k, v in out.items()}       # beta (C,S,p), tau (C,S), a (C,S,N)


def _tau_noncentred(eta, g, w, kappa, xb, tau_scale, rng):
    """tau | eta, omega, beta: exact truncated normal under HalfNormal(tau_scale) (a = tau * eta)."""
    ce = eta[g]
    pt = np.sum(w * ce * ce) + 1.0 / tau_scale ** 2
    mt = np.sum(ce * (kappa - w * xb)) / pt
    sd = 1.0 / np.sqrt(pt)
    return max(float(truncnorm.rvs((0 - mt) / sd, np.inf, loc=mt, scale=sd, random_state=rng)), 1e-8)


def _gibbs_v2(D, gamma_sd, tau_scale, chains, warmup, draws, seed, random_effect):
    X, y, g = D.X, D.y, D.g
    n, p = X.shape
    N = int(g.max()) + 1
    G = csr_matrix((np.ones(n), (np.arange(n), g)), shape=(n, N))
    kappa = y - 0.5
    lam = 1.0 / prior_sds(D.names, gamma_sd) ** 2
    Xk, Gk = X.T @ kappa, np.bincount(g, kappa, N)
    out = {k: [] for k in ("beta", "tau", "a")}
    for c in range(chains):
        rng = np.random.default_rng([seed, c, 2])
        beta = rng.normal(0, 0.5, p)
        tau = abs(rng.normal(0, tau_scale)) + 1e-3 if random_effect else 0.0
        a = rng.normal(0, tau, N) if random_effect else np.zeros(N)
        B, Tt, A = [], [], []
        for it in range(warmup + draws):
            w = sample_pg1(X @ beta + a[g], rng)
            Xw = X * w[:, None]
            Pm = X.T @ Xw + np.diag(lam)
            if random_effect:
                # (beta, a) | omega, tau jointly: beta from its a-marginal (Schur complement), then a | beta
                S = np.asarray(G.T @ Xw)                              # (N, p) = G' W X
                d = np.bincount(g, w, N) + 1.0 / tau ** 2
                Q = Pm - S.T @ (S / d[:, None])
                l = Xk - S.T @ (Gk / d)
                Lc = np.linalg.cholesky(Q)
                beta = np.linalg.solve(Lc.T, np.linalg.solve(Lc, l) + rng.standard_normal(p))
                a = (Gk - S @ beta) / d + rng.standard_normal(N) / np.sqrt(d)
                # centred scale update (sufficient augmentation)
                tau = max(sample_tau_centred(np.sum(a * a), N, tau_scale, rng), 1e-8)
                # non-centred scale update (ancillary augmentation)
                eta = a / tau
                tau = _tau_noncentred(eta, g, w, kappa, X @ beta, tau_scale, rng)
                a = tau * eta
            else:
                Lc = np.linalg.cholesky(Pm)
                beta = np.linalg.solve(Lc.T, np.linalg.solve(Lc, Xk) + rng.standard_normal(p))
            if it >= warmup:
                B.append(beta.copy()); Tt.append(tau); A.append(a.copy())
        out["beta"].append(B); out["tau"].append(Tt); out["a"].append(A)
    return {k: np.array(v) for k, v in out.items()}


def _loglik(eta, y):
    return float(np.sum(y * log_expit(eta) + (1 - y) * log_expit(-eta)))


def _gibbs_v3(D, gamma_sd, tau_scale, chains, warmup, draws, seed, n_mh=5, step0=0.3, target=0.3):
    """Kernel v3 (PREREG_v3.md): the v2 sweep plus n_mh omega-marginal ridge-rescale MH moves
    (tau, a, beta) -> (c tau, c a, beta + b log c). Step s and ridge direction b adapt in warm-up only."""
    X, y, g = D.X, D.y, D.g
    n, p = X.shape
    N = int(g.max()) + 1
    G = csr_matrix((np.ones(n), (np.arange(n), g)), shape=(n, N))
    kappa = y - 0.5
    lam = 1.0 / prior_sds(D.names, gamma_sd) ** 2
    Xk, Gk = X.T @ kappa, np.bincount(g, kappa, N)
    out = {k: [] for k in ("beta", "tau", "a")}
    acc_post, tot_post = 0, 0
    for c in range(chains):
        rng = np.random.default_rng([seed, c, 3])
        beta = rng.normal(0, 0.5, p)
        tau = abs(rng.normal(0, tau_scale)) + 1e-3
        a = rng.normal(0, tau, N)
        B, Tt, A = [], [], []
        bdir = np.zeros(p); hist = []; s_step = step0; acc_w = []
        for it in range(warmup + draws):
            w = sample_pg1(X @ beta + a[g], rng)
            Xw = X * w[:, None]
            Pm = X.T @ Xw + np.diag(lam)
            S = np.asarray(G.T @ Xw)
            d = np.bincount(g, w, N) + 1.0 / tau ** 2
            Q = Pm - S.T @ (S / d[:, None])
            l = Xk - S.T @ (Gk / d)
            Lc = np.linalg.cholesky(Q)
            beta = np.linalg.solve(Lc.T, np.linalg.solve(Lc, l) + rng.standard_normal(p))
            a = (Gk - S @ beta) / d + rng.standard_normal(N) / np.sqrt(d)
            tau = max(sample_tau_centred(np.sum(a * a), N, tau_scale, rng), 1e-8)
            eta = a / tau
            xb = X @ beta
            tau = _tau_noncentred(eta, g, w, kappa, xb, tau_scale, rng)
            a = tau * eta
            # ridge-rescale moves on the omega-marginal target
            cur = _loglik(xb + a[g], y)
            for _ in range(n_mh):
                lc = s_step * rng.standard_normal()
                cc = np.exp(lc)
                bn = beta + bdir * lc
                xbn = X @ bn
                new = _loglik(xbn + cc * a[g], y)
                la = (new - cur - ((cc * tau) ** 2 - tau ** 2) / (2 * tau_scale ** 2) + lc
                      - 0.5 * np.sum(lam * (bn ** 2 - beta ** 2)))
                ok = np.log(rng.random()) < la
                if it >= warmup:
                    tot_post += 1; acc_post += ok
                else:
                    acc_w.append(ok)
                if ok:
                    tau, a, cur, beta, xb = cc * tau, cc * a, new, bn, xbn
            if it < warmup:
                hist.append(np.concatenate([[np.log(tau)], beta]))
                if it in (warmup // 4, warmup // 2, 3 * warmup // 4):
                    H = np.array(hist[len(hist) // 2:])
                    lt = H[:, 0] - H[:, 0].mean()
                    bdir = (H[:, 1:] - H[:, 1:].mean(0)).T @ lt / (lt @ lt)
                if it % 100 == 99 and acc_w:
                    s_step *= np.exp(np.mean(acc_w[-100 * n_mh:]) - target)
            else:
                B.append(beta.copy()); Tt.append(tau); A.append(a.copy())
        out["beta"].append(B); out["tau"].append(Tt); out["a"].append(A)
    res = {k: np.array(v) for k, v in out.items()}
    res["mh_accept"] = acc_post / max(tot_post, 1)
    return res


# ------------------------------------------------------------------ estimands
def ape(D: Design, post, pop_reps=20, seed=0, block_elems=2_000_000):
    """Existing-dossier and population average partial effects of y_prev (per draw, shape (C,S))."""
    rng = np.random.default_rng(seed)
    X, g, ig = D.X, D.g, D.i_gamma
    B, Tau, A = post["beta"], post["tau"], post["a"]
    C, S, _ = B.shape
    base_x = X.copy(); base_x[:, ig] = 0.0
    ex = np.empty((C, S)); pop = np.empty((C, S))
    blk = max(1, int(block_elems // max(len(g), 1)))               # draws per block (bounded memory); RNG order unchanged
    blocks = [slice(i, min(i + blk, S)) for i in range(0, S, blk)]
    for c in range(C):
        gam = B[c][:, ig]
        for sl in blocks:
            lin = base_x @ B[c][sl].T                               # (n, block)
            ex[c, sl] = (expit(lin + A[c][sl][:, g].T + gam[sl]) - expit(lin + A[c][sl][:, g].T)).mean(0)
        acc = np.zeros(S)
        for _ in range(pop_reps):
            an = rng.standard_normal((S, int(g.max()) + 1)) * Tau[c][:, None]
            for sl in blocks:
                lin = base_x @ B[c][sl].T
                acc[sl] += (expit(lin + an[sl][:, g].T + gam[sl]) - expit(lin + an[sl][:, g].T)).mean(0)
        pop[c] = acc / pop_reps
    return ex, pop


def summarize_fit(D: Design, post, gamma_sd=1.0, fixed=()):
    """`fixed` may contain only "tau", and only for a no-random-effect fit: every tau draw and every a draw must be
    exactly 0, which is checked here. The exemption is reported. Population APE is never exempt (it still
    depends on the posterior fixed effects). Nothing is dropped silently."""
    if set(fixed) - {"tau"}:
        raise ValueError(f"cannot exempt {sorted(set(fixed) - {'tau'})} from the convergence gate")
    if "tau" in fixed and (np.any(post["tau"] != 0) or np.any(post["a"] != 0)):
        raise ValueError("tau declared fixed, but tau or a draws are not identically 0 (not a no-random-effect fit)")
    ig = D.i_gamma
    gam = post["beta"][..., ig]
    ex, pop = ape(D, post)
    alpha = post["beta"][..., D.names.index("intercept")]
    flat = gam.ravel()
    summ = {k: dg.summarize(k, v) for k, v in
            (("gamma", gam), ("tau", post["tau"]), ("alpha", alpha), ("ape_existing", ex), ("ape_population", pop))}
    # every required estimand must have finite diagnostics inside the bounds; undefined never counts as converged
    gate = all(np.isfinite(s["rhat"]) and np.isfinite(s["ess_bulk"]) and s["rhat"] <= 1.01 and s["ess_bulk"] >= 400
               for k, s in summ.items() if k not in fixed)
    return {"gamma_median": float(np.median(flat)), "gamma_ci": [float(np.quantile(flat, .025)), float(np.quantile(flat, .975))],
            "P_gamma_gt0": float(np.mean(flat > 0)), "odds_ratio_median": float(np.exp(np.median(flat))),
            "contraction_gamma": float(1 - flat.var() / gamma_sd ** 2),
            "ape_existing": [float(np.median(ex)), float(np.quantile(ex, .025)), float(np.quantile(ex, .975))],
            "ape_population": [float(np.median(pop)), float(np.quantile(pop, .025)), float(np.quantile(pop, .975))],
            "tau_median": float(np.median(post["tau"])), "tau_ci": [float(np.quantile(post["tau"], .025)), float(np.quantile(post["tau"], .975))],
            "diagnostics": summ, "converged": bool(gate), "gate_exempt_fixed": sorted(fixed)}


# ------------------------------------------------------------------ posterior predictive checks
def _stats(Y, qtype_full):
    hh = Y[:, 1:] * Y[:, :-1]
    out = {"HH": int(hh.sum()), "H_total": int(Y.sum()), "H_dossiers": int((Y.sum(1) > 0).sum())}
    for k in ("lookup",) + QTYPES:
        out[f"HH_cur_{k}"] = int((hh * (qtype_full[:, 1:] == k)).sum())
    for t in range(T):
        out[f"H_turn{t + 1}"] = int(Y[:, t].sum())
    runs = []
    for r in Y:
        L = 0
        for v in list(r) + [0]:
            if v:
                L += 1
            elif L:
                runs.append(L); L = 0
    out["max_run"] = int(max(runs) if runs else 0)
    out["runs_ge2"] = int(sum(L >= 2 for L in runs))
    return out


def ppc(P, D: Design, post, cre=True, reps=300, seed=0):
    """Replicate turns 2..6 forward from the observed turn-1 outcome, using posterior draws."""
    rng = np.random.default_rng(seed)
    B, A = post["beta"].reshape(-1, post["beta"].shape[-1]), post["a"].reshape(-1, post["a"].shape[-1])
    obs = _stats(D.Y, P["qtype"])
    sims = []
    for r in range(reps):
        s = rng.integers(len(B))
        Ysim = D.Y.copy()
        for t in range(1, T):                                  # columns 1..5 = turns 2..6
            Dt = build_design(P, cre=cre, y_override=Ysim, check_rank=False)  # y_prev, cre_y1 from simulated history
            Xt = Dt.X.reshape(D.Y.shape[0], T - 1, -1)[:, t - 1]
            pr = expit(Xt @ B[s] + A[s])
            Ysim[:, t] = (rng.random(D.Y.shape[0]) < pr).astype(int)
        sims.append(_stats(Ysim, P["qtype"]))
    res = {}
    for k in obs:
        v = np.array([x[k] for x in sims])
        res[k] = {"observed": obs[k], "rep_lo": float(np.quantile(v, .025)), "rep_hi": float(np.quantile(v, .975)),
                  "ppp": float(np.mean(v >= obs[k]))}
    return res
