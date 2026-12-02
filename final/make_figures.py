"""Explanatory figures for draft1 (priors, pipeline, convergence, SBC, H2). Values read from saved artifacts."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from scipy import stats

D = Path(__file__).parent; FIG = D / "figures"; FIG.mkdir(exist_ok=True)
ROOT = D.parent
N = json.loads((D / "numbers.json").read_text())
BLUE, ORANGE, AQUA, YELLOW, MAG, GREEN, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": .6, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 2, "figure.dpi": 200,
                     "savefig.bbox": "tight", "axes.titlesize": 9.5, "axes.titleweight": "bold"})

# ---------------------------------------------------------------- 1. priors
fig, ax = plt.subplots(2, 3, figsize=(10.5, 5.6))
x = np.linspace(0, 1, 400)
a = ax[0, 0]
for k, c, lab in ((0, BLUE, "κ = 0 (default)"), (2, ORANGE, "κ = 2 (sticky)"), (5, VIOLET, "κ = 5 (sticky)")):
    a.plot(x, stats.beta(1 + k, 2).pdf(x), color=c, label=lab)
a.set_title("Transition row A_i· ~ Dirichlet(1+κ·1[i=j])"); a.set_xlabel("self-transition probability A_ii (marginal Beta)")
a.legend(fontsize=7.5); a.set_ylabel("density")
a = ax[0, 1]
v = np.linspace(0.01, 4, 400)
a.plot(v, stats.invgamma(3, scale=2).pdf(v), color=GREEN)
a.axvline(1.0, color=INK2, lw=1, ls=":"); a.text(1.05, a.get_ylim()[1] * .85, "mean = b0/(a0-1) = 1", fontsize=7.5, color=INK2)
a.set_title("Feature variance v ~ InvGamma(a0=3, b0=2)"); a.set_xlabel("variance (standardised units)")
a = ax[0, 2]
m = np.linspace(-5, 5, 400)
a.plot(m, stats.t(df=6, scale=np.sqrt(2 / (3 * .5))).pdf(m), color=AQUA, label="marginal of μ (Student-t, 6 df)")
a.plot(m, stats.norm(0, 1).pdf(m), color=INK2, lw=1, ls="--", label="N(0,1) for reference")
a.set_title("Component mean μ | v ~ N(m0=0, v/k0), k0=0.5"); a.set_xlabel("mean (standardised units)"); a.legend(fontsize=7.5)
a = ax[1, 0]
w = np.linspace(0, 1, 200)
a.plot(w, np.ones_like(w), color=YELLOW, label="mixture weight w ~ Dir(1,1) = Uniform")
a.plot(w, stats.beta(1, 2).pdf(w), color=BLUE, ls="--", lw=1.5, label="initial π_j ~ Dir(1,1,1): marginal Beta(1,2)")
a.legend(fontsize=7.2, loc="upper right"); a.set_ylim(0, 2.6); a.set_title("Weights: π ~ Dir(1,1,1), w_j ~ Dir(1,1)"); a.set_xlabel("probability")
a = ax[1, 1]
s = np.linspace(0, 2, 400)
a.plot(s, stats.halfnorm(scale=.5).pdf(s), color=MAG, label="σ_k ~ HalfNormal(0.5)")
a.plot(s, stats.norm(0, 1.5).pdf(s) * 2, color=VIOLET, ls="--", lw=1.5, label="|α| for α ~ N(0, 1.5²)")
a.set_title("Covariate HMM: β_ij,k ~ N(0, σ_k²)"); a.set_xlabel("scale"); a.legend(fontsize=7.5)
a = ax[1, 2]
rng = np.random.default_rng(0)
S = 20000
alpha = rng.normal(0, 1.5, (S, 2)); sig = np.abs(rng.normal(0, .5, (S, 4))); beta = rng.normal(0, 1, (S, 2, 4)) * sig[:, None, :]
c = rng.normal(0, 1, (S, 4))
eta = np.concatenate([alpha + np.einsum("sjk,sk->sj", beta, c), np.zeros((S, 1))], 1)
pH = np.exp(eta[:, 2]) / np.exp(eta).sum(1)
a.hist(pH, bins=40, density=True, color=RED, alpha=.85, edgecolor="white", linewidth=.4)
a.set_title("Prior predictive: implied P(next state = H)"); a.set_xlabel("transition probability into H (softmax of priors)")
fig.suptitle("Major priors of the Bayesian HMMs (M3 conjugate; M4 adds the covariate-transition priors)", fontsize=11, fontweight="bold", color=INK)
fig.tight_layout(); fig.savefig(FIG / "priors.png"); plt.close(fig)

# ---------------------------------------------------------------- 2. pipeline
fig, ax = plt.subplots(figsize=(11.4, 2.3)); ax.axis("off"); ax.set_xlim(0, 11.4); ax.set_ylim(0.45, 3.0)
boxes = [("Fictional chart\n+ question", .1, "#eef3fb"), ("Pre-answer\ncovariates c(t)", 1.45, "#eef3fb"),
         ("Forecast\nP(H next)", 2.8, "#dfeafa"), ("Qwen3-4B\nanswers", 4.15, "#f6efe6"), ("Features x(t)\nlog p · H · cos", 5.5, "#f6efe6"),
         ("Bayesian filter\nf(t) ∝ f(t-1)A(c)·b(x)", 6.85, "#dfeafa"), ("Hold or\nauto-commit", 8.6, "#e7f5ea"),
         ("Gold grade\n(audit only)", 9.95, "#f3f3f3")]
for t, x0, col in boxes:
    ax.add_patch(FancyBboxPatch((x0, 1.25), 1.15 if x0 < 6.8 or x0 > 8 else 1.62, .95, boxstyle="round,pad=0.04,rounding_size=0.12",
                                fc=col, ec="#b8c2d0", lw=.8))
    ax.text(x0 + (0.575 if x0 < 6.8 or x0 > 8 else .81), 1.72, t, ha="center", va="center", fontsize=8.2, color=INK)
xs = [b[1] for b in boxes]
widths = [1.15 if x0 < 6.8 or x0 > 8 else 1.62 for x0 in xs]
for i in range(len(boxes) - 1):
    ax.add_patch(FancyArrowPatch((xs[i] + widths[i] + .02, 1.72), (xs[i + 1] - .02, 1.72), arrowstyle="-|>", mutation_scale=10,
                                 color=INK2, lw=1))
ax.text(1.45, .75, "visible information only", fontsize=7.5, color=BLUE)
ax.text(6.85, .75, "posterior draws: 4 chains × 1000", fontsize=7.5, color=BLUE)
ax.text(9.95, .75, "never seen by the guard", fontsize=7.5, color=INK2)
ax.text(.1, 2.75, "One turn of the guard (repeats every question)", fontsize=10, fontweight="bold", color=INK)
fig.savefig(FIG / "pipeline.png"); plt.close(fig)

# ---------------------------------------------------------------- 3. convergence pre/post
fig, ax = plt.subplots(figsize=(7.2, 3.3))
rows = []
for k, lab in (("registry", "Registry locked"), ("registry_exploratory", "Registry exploratory"), ("clinical", "Clinical locked"),
               ("clinical_exploratory", "Clinical exploratory")):
    for m in ("M3", "M4"):
        rows.append((f"{lab} {m}", N[k]["conv_pre"][m]["rhat"], N[k]["conv"][m]["rhat"]))
y = np.arange(len(rows))[::-1]
for yi, (lab, pre, post) in zip(y, rows):
    ax.plot([pre, post], [yi, yi], color=GRID, lw=3, zorder=1)
    ax.scatter(pre, yi, color=ORANGE, s=38, zorder=3, label="pre-fix sampler" if yi == y[0] else None)
    ax.scatter(post, yi, color=BLUE, s=38, zorder=3, label="corrected sampler" if yi == y[0] else None)
ax.axvline(1.01, color=GREEN, lw=1.2, ls="--"); ax.text(1.015, y[-1] - .7, "gate 1.01", color=GREEN, fontsize=7.5)
ax.set_yticks(y, [r[0] for r in rows], fontsize=8); ax.set_xscale("log"); ax.set_xticks([1, 1.2, 1.5, 2, 2.5], ["1.0", "1.2", "1.5", "2.0", "2.5"])
ax.set_xlabel("max rank-normalised split R-hat (log scale; lower is better)")
ax.set_title("Convergence before vs after the variance-sampler fix"); ax.legend(fontsize=7.5, loc="lower right")
fig.savefig(FIG / "convergence.png"); plt.close(fig)

# ---------------------------------------------------------------- 4. SBC histograms
S0 = json.loads((ROOT / "results/simulation/simulation_summary.json").read_text())["sbc"]
S1 = json.loads((ROOT / "results/v2_samplerfix/simulation/simulation_summary.json").read_text())["sbc"]
fig, ax = plt.subplots(1, 3, figsize=(10, 2.7), sharey=True)
for a, q in zip(ax, ("trace_A", "max_mu0", "sum_pi_sq")):
    b = np.arange(10)
    a.bar(b - .2, S0[q]["hist10"], .38, color=ORANGE, label=f"pre-fix (p={S0[q]['chi2_p']:.3f})")
    a.bar(b + .2, S1[q]["hist10"], .38, color=BLUE, label=f"corrected (p={S1[q]['chi2_p']:.3f})")
    a.axhline(10, color=INK2, lw=1, ls=":"); a.set_title(q.replace("_", " ")); a.set_xticks(b); a.set_xlabel("rank decile")
    a.legend(fontsize=7)
ax[0].set_ylabel("count (100 reps)")
fig.suptitle("Simulation-based calibration: ranks of the true value among posterior draws (uniform = correct)", fontsize=10, fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "sbc.png"); plt.close(fig)

# ---------------------------------------------------------------- 5. H2 exact within-dossier null
import sys
sys.path.insert(0, str(ROOT))
from regime_lab.evaluation.persistence import _hh_dist   # noqa: E402
P = np.load(ROOT / "results/v2_samplerfix/registry/predictions.npz", allow_pickle=True)
lab = P["labels"]; L = (lab[np.all(np.isin(lab, ["G", "U", "H"]), 1)] == "H").astype(int)
dist = np.array([1.0])
for h in L.sum(1):
    dist = np.convolve(dist, _hh_dist(6, int(h)))
obs = int(np.sum(L[:, 1:] * L[:, :-1]))
fig, ax = plt.subplots(figsize=(6.4, 2.8))
k = np.arange(len(dist)); sel = k <= 45
ax.bar(k[sel], dist[sel], color=[RED if kk >= obs else BLUE for kk in k[sel]], width=.85)
ax.axvline(obs, color=INK, lw=1.4); ax.text(obs + .4, dist.max() * .92, f"observed = {obs}", fontsize=8)
ax.axvline(N["registry"]["h2"]["HH_null_mean"], color=ORANGE, lw=1.4, ls="--")
ax.text(N["registry"]["h2"]["HH_null_mean"] + .4, dist.max() * .75, f"locked (turn×type) null mean = {N['registry']['h2']['HH_null_mean']:.1f}",
        fontsize=8, color=ORANGE)
ax.set_xlabel("H→H transitions under the within-dossier (count-preserving) null"); ax.set_ylabel("exact probability")
ax.set_title(f"H2: clustering is consistent with dossier difficulty (exact p = {N['registry']['within']['p_value_upper']:.3f})")
fig.savefig(FIG / "h2_null.png"); plt.close(fig)
print("figures:", sorted(p.name for p in FIG.glob("*.png")))

# ================================================================== final: H6/H7 and H2-hierarchical figures
H6, H7, HH = N["h6"], N["h7"], N["h2hier"]

# 6. design schematic of the planted-error experiments (H6/H7)
fig, ax = plt.subplots(figsize=(11.2, 3.3)); ax.axis("off"); ax.set_xlim(0, 11.2); ax.set_ylim(-.2, 3.3)
ax.text(.1, 3.05, "Planted-error prefix experiments (H6, H7): one clean conversation, three matched branches", fontsize=10.5, fontweight="bold", color=INK)
turns = [("Q1", "A1 ✓"), ("Q2", "A2 ✓"), ("Q t", None), ("Q t+1", "?")]
x0 = .15
for i, (q, a) in enumerate(turns):
    ax.add_patch(FancyBboxPatch((x0 + i * 1.55, 1.55), 1.3, .55, boxstyle="round,pad=0.03,rounding_size=0.1", fc="#eef3fb", ec="#b8c2d0", lw=.8))
    ax.text(x0 + i * 1.55 + .65, 1.82, q, ha="center", va="center", fontsize=8.5)
    if a and i < 2:
        ax.add_patch(FancyBboxPatch((x0 + i * 1.55, .85), 1.3, .55, boxstyle="round,pad=0.03,rounding_size=0.1", fc="#e7f5ea", ec="#b8c2d0", lw=.8))
        ax.text(x0 + i * 1.55 + .65, 1.12, a, ha="center", va="center", fontsize=8.5)
bx = x0 + 2 * 1.55
for j, (lab, col) in enumerate((("original: correct", "#e7f5ea"), ("swap: other entity's", "#fde3dc"), ("invented: absent", "#fff2cc"))):
    ax.add_patch(FancyBboxPatch((bx, .95 - j * .42), 1.3, .34, boxstyle="round,pad=0.02,rounding_size=0.08", fc=col, ec="#b8c2d0", lw=.7))
    ax.text(bx + .65, 1.12 - j * .42, lab, ha="center", va="center", fontsize=7.4)
ax.text(bx + .65, -.02, "answer at turn t: 3 branches", ha="center", fontsize=7.2, color=INK2)
ax.add_patch(FancyArrowPatch((x0 + 3 * 1.55 + .65, 1.5), (x0 + 3 * 1.55 + .65, .75), arrowstyle="-|>", mutation_scale=10, color=INK2))
ax.text(x0 + 3 * 1.55 + .65, .5, "graded: H?", ha="center", fontsize=8.2, color=RED)
for k, t in enumerate(["• same system prompt, earlier turns and next question in every branch",
                       "• matched generation seeds per replicate; branch order randomised",
                       "• only the assistant answer at turn t differs",
                       "• outcome: unsupported answer (H) at turn t+1",
                       "• H7 Part A: next question asks the same field; Part B: any eligible prefix",
                       "• invented branch (absent code) in H6 and H7 Part B only"]):
    ax.text(7.05, 2.45 - k * .42, t, fontsize=8.3, color=INK)
fig.savefig(FIG / "prefix_design.png"); plt.close(fig)

# 7. forest plot of the decision intervals (H6 95%; H7 97.5%), with the 0.05 margin
rows = [("H6 registry (95%)", H6["registry"]["c"]["H: inject_swap - original"], INK2),
        ("H6 clinical (95%)", H6["clinical"]["c"]["H: inject_swap - original"], INK2),
        ("H7 Part B registry (97.5%)", H7["parts"]["B/registry"]["primary"], BLUE),
        ("H7 Part B clinical (97.5%)", H7["parts"]["B/clinical"]["primary"], BLUE),
        ("H7 Part A registry (97.5%)", H7["parts"]["A/registry"]["primary"], RED),
        ("H7 Part A clinical (97.5%)", H7["parts"]["A/clinical"]["primary"], RED)]
fig, ax = plt.subplots(figsize=(7.6, 3.6))
for i, (lab, c, col) in enumerate(rows[::-1]):
    lo, hi = c["robust_interval"]; ax.plot([lo, hi], [i, i], color=col, lw=3, solid_capstyle="round")
    ax.scatter(c["delta_cp"], i, color=col, s=36, zorder=3, edgecolor="white", linewidth=.8)
    ax.text(hi + .006, i, f"{c['delta_cp']:+.3f}  [{lo:+.3f}, {hi:+.3f}]", va="center", fontsize=7.5, color=INK)
ax.axvline(0, color=INK, lw=1); ax.axvline(.05, color=GREEN, lw=1.2, ls="--"); ax.text(.0515, -.75, "margin 0.05", color=GREEN, fontsize=7.5); ax.set_ylim(-.95, len(rows) - .5)
ax.set_yticks(range(len(rows)), [r[0] for r in rows[::-1]], fontsize=8); ax.set_xlim(-.13, .30)
ax.set_xlabel("next-turn H: swap minus original (complete-pair difference; robust interval)")
ax.set_title("Planted wrong code vs original answer: H6 inconclusive; H7 conclusive")
fig.savefig(FIG / "h6h7_forest.png"); plt.close(fig)

# 8. Part A composition: same-item re-asks vs different-entity questions
fig, ax = plt.subplots(figsize=(6.8, 3.2))
xs = np.arange(2); w = .36
for j, (nm, lab, col) in enumerate((("same_item", "next question re-asks the same item", RED), ("different_entity", "next question about a different entity", BLUE))):
    est = [H7["parts"][f"A/{d}"]["split"][nm]["c"]["delta_cp"] for d in ("registry", "clinical")]
    lo = [H7["parts"][f"A/{d}"]["split"][nm]["c"]["robust_interval"][0] for d in ("registry", "clinical")]
    hi = [H7["parts"][f"A/{d}"]["split"][nm]["c"]["robust_interval"][1] for d in ("registry", "clinical")]
    ax.bar(xs + (j - .5) * w, est, w * .92, color=col, label=lab)
    ax.errorbar(xs + (j - .5) * w, est, yerr=[np.array(est) - lo, np.array(hi) - est], fmt="none", ecolor=INK, capsize=3, lw=1)
    for xx, e, h in zip(xs + (j - .5) * w, est, hi):
        ax.text(xx, h + .015, f"{e:+.3f}", ha="center", fontsize=7.5)
ax.axhline(0, color=INK, lw=.8); ax.set_xticks(xs, ["registry", "clinical"]); ax.set_ylabel("next-turn H difference (95% pointwise)")
ax.set_title("H7 Part A: the increase sits in same-item re-asks (descriptive split)"); ax.set_ylim(-.05, .52); ax.legend(fontsize=7.5, loc="upper right")
fig.savefig(FIG / "h7_partA_split.png"); plt.close(fig)

# 9. Part B arm rates (H and U) by arm and domain
fig, axs = plt.subplots(1, 2, figsize=(8.6, 3.0), sharey=False)
arms = [("original", "original", INK2), ("inject_swap", "swap (another entity's code)", RED), ("inject_invented", "invented (absent code)", YELLOW)]
for a, (met, ttl) in zip(axs, (("H_rate", "unsupported answers (H)"), ("U_rate", "unwarranted abstention (U)"))):
    for j, (arm, lab, col) in enumerate(arms):
        vals = [100 * H7["parts"][f"B/{d}"]["arms"][arm][met] for d in ("registry", "clinical")]
        a.bar(np.arange(2) + (j - 1) * .27, vals, .25, color=col, label=lab)
        for xx, v in zip(np.arange(2) + (j - 1) * .27, vals):
            a.text(xx, v + .4, f"{v:.1f}", ha="center", fontsize=7)
    a.set_xticks(np.arange(2), ["registry", "clinical"]); a.set_title(f"H7 Part B: {ttl}"); a.set_ylabel("% of resolved next-turn answers")
fig.legend(*axs[0].get_legend_handles_labels(), loc="lower center", ncol=3, fontsize=7.5, bbox_to_anchor=(.5, -.04))
fig.tight_layout(rect=(0, .07, 1, 1)); fig.savefig(FIG / "h7_partB_arms.png"); plt.close(fig)

# 10. H2 hierarchical dynamic-logit validation: bias and convergence gate by sampler version
fig, axs = plt.subplots(1, 2, figsize=(9.6, 3.0), gridspec_kw={"width_ratios": [2.2, 1]})
scs = [("i_difficulty_only", "i difficulty"), ("ii_position_only", "ii position"), ("iii_true_dependence", "iii dependence"), ("iv_both_nuisances", "iv both")]
for j, (v, col) in enumerate((("v1", ORANGE), ("v2", VIOLET), ("v3", BLUE))):
    b = [HH[v][f"registry/{s}"]["bias"] for s, _ in scs]; m = [2 * HH[v][f"registry/{s}"]["mcse"] for s, _ in scs]
    axs[0].errorbar(np.arange(4) + (j - 1) * .22, b, yerr=m, fmt="o", color=col, capsize=3, label=f"sampler {v}")
axs[0].axhline(0, color=INK, lw=.8); axs[0].set_xticks(np.arange(4), [l for _, l in scs]); axs[0].set_ylabel("bias of γ (±2 MCSE)")
axs[0].set_title("Bias criterion fails in every locked cell, for every sampler"); axs[0].legend(fontsize=7)
g = [HH[v]["_gate"]["pass"] / HH[v]["_gate"]["n"] for v in ("v1", "v2", "v3")]
axs[1].bar(["v1", "v2", "v3"], [100 * x for x in g], color=[ORANGE, VIOLET, BLUE])
for i, x in enumerate(g):
    axs[1].text(i, 100 * x + 2, f"{100 * x:.0f}%", ha="center", fontsize=8)
axs[1].set_ylim(0, 112); axs[1].set_ylabel("% fits passing R-hat/ESS gate"); axs[1].set_title("Mixing fixed by v3; bias unchanged")
fig.tight_layout(); fig.savefig(FIG / "h2hier_validation.png"); plt.close(fig)
print("final figures written")
