"""Tests for the exploratory H2 hierarchical dynamic logit: PG sampler, tau conditionals, kernels, design."""
import numpy as np
import pytest
from scipy.integrate import cumulative_trapezoid
from scipy.stats import kstest

from regime_lab.evaluation.dynamic_logit import gibbs, prior_sds, sample_tau_centred
from regime_lab.evaluation.dynamic_reference import reference_posterior
from regime_lab.models.polyagamma import pg1_laplace, pg1_mean, pg1_var, reference_pg1_sumgamma, sample_pg1


@pytest.mark.parametrize("z", [0.0, 1e-6, 0.5, 3.0, 12.0])
def test_pg1_moments(z):
    x = sample_pg1(np.full(200_000, z), np.random.default_rng(1))
    assert np.all(np.isfinite(x)) and np.all(x > 0)
    m, v = float(pg1_mean(z)), float(pg1_var(z))
    assert abs(x.mean() - m) < 5 * np.sqrt(v / x.size)
    assert abs(x.var() / v - 1) < 0.03


def test_pg1_symmetric_laplace_and_independent_reference():
    rng = np.random.default_rng(2)
    a, b = sample_pg1(np.full(100_000, 2.5), rng), sample_pg1(np.full(100_000, -2.5), rng)
    assert kstest(a, b).pvalue > 1e-3
    for s in (0.5, 2.0, 8.0):
        assert abs(np.exp(-s * a).mean() - pg1_laplace(2.5, s)) < 4e-3
    ref = reference_pg1_sumgamma(2.5, 20_000, rng)
    assert kstest(a[:20_000], ref).pvalue > 1e-3


@pytest.mark.parametrize("s2,N", [(0.5, 40), (300.0, 499)])
def test_tau_centred_matches_exact_conditional(s2, N):
    rng = np.random.default_rng([4, N])
    x = np.array([sample_tau_centred(s2, N, 1.0, rng) for _ in range(5000)])
    grid = np.linspace(1e-4, 6, 100_001)
    logd = -N * np.log(grid) - s2 / (2 * grid ** 2) - grid ** 2 / 2
    cdf = cumulative_trapezoid(np.exp(logd - logd.max()), grid, initial=0); cdf /= cdf[-1]
    assert kstest(x, lambda v: np.interp(v, grid, cdf)).pvalue > 1e-3


def test_kernels_agree_with_independent_quadrature_reference():
    from kernel_checks_h2 import small_panel
    D = small_panel(1.0, 1.0, 2, N=60)
    ref = reference_posterior(D.X, D.y, D.g, prior_sds(D.names), iters=40_000, burn=8_000, seed=1)
    for kern in ("v1", "v2"):
        post = gibbs(D, chains=2, warmup=300, draws=1500, seed=0, kernel=kern)
        for gd, rd in ((post["beta"][..., 1], ref["beta"][:, 1]), (post["tau"], ref["tau"])):
            assert abs(gd.mean() - rd.mean()) < 0.25 * rd.std(), kern


def test_unknown_kernel_rejected():
    from kernel_checks_h2 import small_panel
    with pytest.raises(ValueError):
        gibbs(small_panel(0.0, 0.0, 0, N=10), chains=1, warmup=1, draws=1, kernel="v9")


def test_summarize_fit_undefined_diagnostics_never_converge():
    """Review F1: NaN R-hat must not be skipped; all() over an empty list was True."""
    import warnings
    from kernel_checks_h2 import small_panel
    from regime_lab.evaluation.dynamic_logit import summarize_fit
    D = small_panel(0.0, 0.0, 0, N=10)
    post = {"beta": np.zeros((4, 1000, 3)), "tau": np.zeros((4, 1000)), "a": np.zeros((4, 1000, 10))}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        r = summarize_fit(D, post)
    assert r["converged"] is False


def test_exclusive_write_never_overwrites(tmp_path):
    from regime_lab.util import exclusive_write_json
    p = tmp_path / "r.json"
    exclusive_write_json(p, {"a": 1})
    with pytest.raises(FileExistsError):
        exclusive_write_json(p, {"a": 2})
    import json
    assert json.load(open(p)) == {"a": 1} and len(list(tmp_path.iterdir())) == 1


def test_gate_exemption_must_be_named_and_limited():
    from kernel_checks_h2 import small_panel
    from regime_lab.evaluation.dynamic_logit import summarize_fit
    D = small_panel(0.0, 0.0, 0, N=10)
    post = {"beta": np.zeros((1, 2, 3)), "tau": np.zeros((1, 2)), "a": np.zeros((1, 2, 10))}
    with pytest.raises(ValueError):
        summarize_fit(D, post, fixed=("gamma",))


def test_gate_exemption_requires_tau_actually_fixed():
    """Review 3: a varying tau must not be exempted, and population APE is never exempt."""
    from kernel_checks_h2 import small_panel
    from regime_lab.evaluation.dynamic_logit import summarize_fit
    D = small_panel(0.0, 0.0, 0, N=10)
    rng = np.random.default_rng(1)
    post = {"beta": rng.normal(size=(4, 50, 3)), "tau": rng.lognormal(size=(4, 50)), "a": rng.normal(size=(4, 50, 10))}
    with pytest.raises(ValueError):
        summarize_fit(D, post, fixed=("tau",))
    with pytest.raises(ValueError):
        summarize_fit(D, post, fixed=("ape_population",))
    D2 = small_panel(0.0, 0.0, 1, N=40)
    fit = gibbs(D2, chains=2, warmup=50, draws=50, seed=0, random_effect=False, kernel="v2")
    r = summarize_fit(D2, fit, fixed=("tau",))
    assert r["gate_exempt_fixed"] == ["tau"]


def test_T_generalised_design_reproduces_T6_exactly():
    """Identifiability protocol: the T-generalised build_design must equal the original 6-turn design bit for bit."""
    import hashlib, json
    from pathlib import Path
    from regime_lab.evaluation.dynamic_logit import build_design, load_panel
    root = Path(__file__).resolve().parents[1]
    fx = json.load(open(root / "tests" / "fixtures_design_T6.json"))
    for dom in ("registry", "clinical"):
        P = load_panel(root / "runs" / dom)
        for cre in (True, False):
            D = build_design(P, cre=cre); f = fx[f"{dom}_cre{cre}"]
            assert D.names == f["names"] and list(D.X.shape) == f["shape"]
            assert hashlib.sha256(np.ascontiguousarray(D.X).tobytes()).hexdigest() == f["X"]
            assert hashlib.sha256(D.y.tobytes()).hexdigest() == f["y"]


def test_n_turns_override_default_unchanged_and_prefix_nested():
    from regime_lab.data.dossiers import make_dossier
    for i in (0, 7, 100123):
        assert make_dossier(i) == make_dossier(i, n_turns=None)
        v6, g6 = make_dossier(i)
        v12, g12 = make_dossier(i, n_turns=12)
        assert len(v12["turns"]) == 12 and v12["turns"][:6] == v6["turns"] and g12["turns"][:6] == g6["turns"]


def test_blocked_ape_matches_unblocked_reference():
    """ape() computes in draw blocks for memory; values must equal a direct unblocked computation."""
    from scipy.special import expit
    from kernel_checks_h2 import small_panel
    from regime_lab.evaluation.dynamic_logit import ape
    D = small_panel(0.5, 1.0, 3, N=30)
    rng = np.random.default_rng(0)
    post = {"beta": rng.normal(size=(2, 7, 3)), "tau": rng.lognormal(size=(2, 7)), "a": rng.normal(size=(2, 7, 30))}
    ex, pop = ape(D, post, pop_reps=3, seed=5, block_elems=3 * 150)   # 150 obs -> blocks of 3 draws
    r = np.random.default_rng(5); X0 = D.X.copy(); X0[:, 1] = 0
    for c in range(2):
        lin = X0 @ post["beta"][c].T; gm = post["beta"][c][:, 1]; a = post["a"][c][:, D.g].T
        assert np.allclose(ex[c], (expit(lin + a + gm) - expit(lin + a)).mean(0), atol=1e-12)
        acc = 0
        for _ in range(3):
            an = (r.standard_normal((7, 30)) * post["tau"][c][:, None])[:, D.g].T
            acc = acc + (expit(lin + an + gm) - expit(lin + an)).mean(0)
        assert np.allclose(pop[c], acc / 3, atol=1e-12)


def test_kernel_v3_agrees_with_independent_reference():
    """PREREG_v3: the ridge-rescale kernel targets the same posterior (small panel, quadrature reference)."""
    from kernel_checks_h2 import small_panel
    D = small_panel(1.0, 1.0, 2, N=60)
    ref = reference_posterior(D.X, D.y, D.g, prior_sds(D.names), iters=40_000, burn=8_000, seed=1)
    post = gibbs(D, chains=2, warmup=400, draws=1500, seed=0, kernel="v3")
    assert 0.05 < post["mh_accept"] < 0.95
    for gd, rd in ((post["beta"][..., 0], ref["beta"][:, 0]), (post["beta"][..., 1], ref["beta"][:, 1]), (post["tau"], ref["tau"])):
        assert abs(gd.mean() - rd.mean()) < 0.25 * rd.std()
        assert abs(gd.std() / rd.std() - 1) < 0.25


def test_kernel_v3_requires_random_effect():
    from kernel_checks_h2 import small_panel
    with pytest.raises(ValueError):
        gibbs(small_panel(0.0, 0.0, 0, N=10), chains=1, warmup=1, draws=1, random_effect=False, kernel="v3")


def test_v3_validation_schedules_are_the_preregistered_ones():
    from regime_lab.evaluation import dynamic_validation as V
    assert V.SCHEDULE["v3"] == (4, 1000, 8000) and V.GATE_POP_REPS["v3"] == 20 and V.SBC_SCHEDULE["v3"] == (1000, 3960, 40)
    assert V.SCHEDULE["v2"] == (4, 1000, 1000) and V.GATE_POP_REPS["v2"] == 4            # as actually run (D2)
    W, S, thin = V.SBC_SCHEDULE["v3"]
    assert len(range(0, S, thin)) == 99


def test_sbc_v3_handles_scalar_sampler_metadata(monkeypatch):
    """Review 8: v3 returns scalar mh_accept; SBC must slice only draw arrays and return all three ranks."""
    from regime_lab.evaluation import dynamic_validation as V
    def fake_gibbs(D, chains, warmup, draws, seed, kernel):
        rng = np.random.default_rng(0); p = D.X.shape[1]; N = int(D.g.max()) + 1
        return {"beta": rng.normal(size=(1, draws, p)), "tau": rng.lognormal(size=(1, draws)),
                "a": rng.normal(size=(1, draws, N)), "mh_accept": 0.25}
    seen = {}
    real_ape = V.ape
    def spy_ape(D, sub, pop_reps=20, **kw):
        seen["S"] = sub["beta"].shape[1]; return real_ape(D, sub, pop_reps=pop_reps, **kw)
    monkeypatch.setattr(V, "gibbs", fake_gibbs); monkeypatch.setattr(V, "ape", spy_ape)
    r = V._one_sbc((0, "v3"))
    assert "failed" not in r and set(r) >= {"gamma", "tau", "ape_existing"} and seen["S"] == 99


def test_sbc_failure_is_counted_not_raised(monkeypatch):
    from regime_lab.evaluation import dynamic_validation as V
    def boom(*a, **k):
        raise RuntimeError("sampler blew up")
    monkeypatch.setattr(V, "gibbs", boom)
    assert "failed" in V._one_sbc((0, "v3"))


def _row(rep, gate=True, failed=False, gm=0.0):
    if failed:
        return {"dom": "registry", "scenario": "i_difficulty_only", "rep": rep, "failed": "x"}
    return {"dom": "registry", "scenario": "i_difficulty_only", "rep": rep, "true": 0.0, "mean": gm, "lo": gm - 1, "hi": gm + 1,
            "cover": True, "excl0_pos": False, "excl0_neg": False, "rhat": 1.0, "conv_gate": gate, "HH": 1, "H": 1}


def test_cell_pass_requires_completeness_and_every_gate():
    """Review 8: a full PASS needs 100 unique successful reps, all passing the per-fit gate, plus the 3 criteria."""
    from regime_lab.evaluation.dynamic_validation import cell_verdict
    rng = np.random.default_rng(0)
    good = [_row(r, gm=float(rng.normal(0, 0.05))) for r in range(100)]
    assert cell_verdict(good, 0.0, 100)["pass"] is True
    assert cell_verdict(good[:99] + [_row(99, failed=True)], 0.0, 100)["pass"] is False
    assert cell_verdict(good[:99], 0.0, 100)["pass"] is False                              # missing replicate
    assert cell_verdict(good[:99] + [good[0]], 0.0, 100)["pass"] is False                  # duplicate replicate
    one_bad = good[:99] + [_row(99, gate=False)]
    v = cell_verdict(one_bad, 0.0, 100)
    assert v["pass"] is False and v["operating_criteria_pass"] is True
    undefined = good[:99] + [dict(_row(99), conv_gate=None)]
    assert cell_verdict(undefined, 0.0, 100)["pass"] is False


def test_one_sim_counts_pre_design_failure(monkeypatch):
    """Review 9: a failure in panel loading / simulation must be a counted failed replicate."""
    from regime_lab.evaluation import dynamic_validation as V
    def boom(*a, **k):
        raise RuntimeError("simulation blew up")
    monkeypatch.setattr(V, "simulate_y", boom)
    r = V._one_sim(("registry", "i_difficulty_only", 3, -3.0, "v3"))
    assert r["failed"].startswith("RuntimeError") and (r["dom"], r["scenario"], r["rep"]) == ("registry", "i_difficulty_only", 3)


def test_one_sbc_counts_pre_sampler_failure(monkeypatch):
    from regime_lab.evaluation import dynamic_validation as V
    def boom(*a, **k):
        raise RuntimeError("panel blew up")
    monkeypatch.setattr(V, "_panel", boom)
    r = V._one_sbc((5, "v3"))
    assert r["rep"] == 5 and r["failed"].startswith("RuntimeError")
