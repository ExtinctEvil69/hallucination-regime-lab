"""Independent reference posterior for the random-intercept logit (validation only).

Integrates each a_n out by Gauss-Hermite quadrature and runs adaptive random-walk Metropolis on
(beta, log tau). Shares no code with the Polya-Gamma Gibbs sampler in `dynamic_logit.py`.
"""
from __future__ import annotations

import numpy as np
from scipy.special import log_expit, logsumexp


def _log_marginal(beta, tau, X, y, g, N, nodes, logw):
    eta = X @ beta                                                    # (n,)
    lin = eta[:, None] + tau * nodes[None, :]                         # (n, K)
    ll = y[:, None] * log_expit(lin) + (1 - y[:, None]) * log_expit(-lin)
    per = np.zeros((N, nodes.size))
    np.add.at(per, g, ll)
    return float(logsumexp(per + logw[None, :], axis=1).sum())


def reference_posterior(X, y, g, prior_sd, tau_scale=1.0, iters=60_000, burn=10_000, seed=0, K=40):
    """Draws of (beta, tau) from the exact marginal posterior (a_n integrated out)."""
    N = int(g.max()) + 1
    x, wts = np.polynomial.hermite_e.hermegauss(K)                    # probabilists' Hermite: weight exp(-z^2/2)
    nodes, logw = x, np.log(wts / np.sqrt(2 * np.pi))
    p = X.shape[1]

    def logpost(th):
        beta, lt = th[:p], th[p]
        tau = np.exp(lt)
        lp = -0.5 * np.sum((beta / prior_sd) ** 2) - 0.5 * (tau / tau_scale) ** 2 + lt    # HalfNormal + Jacobian
        return lp + _log_marginal(beta, tau, X, y, g, N, nodes, logw)

    rng = np.random.default_rng(seed)
    th = np.concatenate([np.zeros(p), [np.log(0.5)]])
    cur = logpost(th)
    cov = np.eye(p + 1) * 0.01
    out, acc = [], 0
    for it in range(iters):
        if it >= 2000 and it % 1000 == 0 and it <= burn:              # adapt during burn-in only
            hist = np.array(out[-min(len(out), 5000):])
            cov = np.cov(hist.T) * (2.38 ** 2 / (p + 1)) + 1e-8 * np.eye(p + 1)
        prop = rng.multivariate_normal(th, cov)
        new = logpost(prop)
        if np.log(rng.random()) < new - cur:
            th, cur = prop, new
            acc += it >= burn
        out.append(th.copy())
    draws = np.array(out[burn:])
    return {"beta": draws[:, :p], "tau": np.exp(draws[:, p]), "accept": acc / (iters - burn)}
