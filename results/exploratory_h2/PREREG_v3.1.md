# H2 hierarchical dynamic logit: amendment v3.1 (computation only), pre-registered

v3.1 supersedes `PREREG_v3.md` (kept, with its hash, for provenance). It was revised after pre-launch review round 8,
still **before any v3 validation output exists**. The kernel, adaptation, seeds and schedules are unchanged from v3.
v3.1 adds the frozen failure handling and verdict definition, names the remaining seeds and diagnostics, and states
the exact adaptation-checkpoint convention. It also fixes two code defects that would have crashed SBC or
over-reported PASS (see the end).

Written after v1 and v2 failed validation (`STATUS_v1.json`, `STATUS_v2.json`) and **before any v3 validation
output exists**. v1 and v2 remain reported as failed; v3 replaces neither. This is an *amended computational
validation*, not an untouched pre-registration: the kernel-development evidence that has already been viewed is
disclosed below.

## Unchanged (locked)
The likelihood, design (31 columns, evidence unstandardised binary), CRE terms, exclusions, priors (α ~ N(0, 2.5²),
γ ~ N(0, 1), others N(0, 1), τ ~ HalfNormal(1)), estimands, scenarios i–vi, data-generating values, α calibration,
replicate data seeds (`[2026, rep, scenario_idx, domain_idx]`), 100 replicates per scenario per domain, and **all
pass criteria**. For registry i–iv: coverage ≥ 0.90, |mean bias of γ| < 2 × simulation SE, and wrong-sign/false
exclusion ≤ 0.05. Per-fit gate: R-hat ≤ 1.01 and bulk ESS ≥ 400 for α, γ, τ and both APEs. Real data are analysed
only if every locked criterion passes. Because section B of the consultation record shows a weak-information
bias, **a bias failure is expected and will be recorded as a failure**, not redefined.

## What changes
### Kernel v3 (one sweep)
1–4. Exactly the v2 sweep: ω ~ PG(1, ψ); (β, a) jointly; centred τ | a (GIG); non-centred τ | η (truncated normal).
5. Five ω-marginal **ridge-rescale** Metropolis moves. Draw ε ~ N(0, s²), set c = e^ε, and propose τ' = cτ, a' = ca,
   β' = β + bε. Accept with log ratio = loglik(Xβ' + a'_g) − loglik(Xβ + a_g) − ((cτ)² − τ²)/2 + ε − ½ Σ_j λ_j (β'_j² − β_j²),
   where λ_j are the prior precisions. The terms are the exact Bernoulli-logit likelihood, the HalfNormal(1) ratio,
   the log-scale Jacobian net of p(a | τ), and the Gaussian prior on β.
### Adaptation (warm-up only; frozen afterwards)
* Step s: starts at 0.3. After every 100th warm-up iteration (it % 100 == 99), s ← s · exp(r − 0.3), where r is the
  acceptance rate of the last 500 warm-up proposals.
* Ridge direction b: starts at 0. At **zero-based** warm-up iteration indices `it ∈ {W//4, W//2, 3W//4}` (with
  W = 1000: it = 250, 500, 750, i.e. after 251, 501 and 751 completed sweeps), it is set to the least-squares slope of
  β on log τ, fitted over the second half of that chain's warm-up history so far: b = Σ(β − β̄)(ℓ − ℓ̄) / Σ(ℓ − ℓ̄)², with ℓ = log τ.
* After warm-up, s and b are fixed, so the retained kernel is a fixed, valid MCMC kernel.
### Initialisation and sampler seeds
Per chain c, `default_rng([seed, c, 3])`; β ~ N(0, 0.5²), τ = |N(0, 1)| + 0.001, a ~ N(0, τ²). Simulation fits use
`seed = rep` (as in v1/v2). SBC fits use `seed = rep + 10000`. The population-APE stream is `seed = rep`.
### Schedules
* Validation simulation fits and any real-data fit: **4 chains × (1000 warm-up + 8000 draws)**.
* SBC: 1 chain × (1000 + 3960), thinned by 40 (L = 99), 200 replicates. v3 has lower per-draw efficiency, so the
  thinning is changed to keep ranks close to independent; this is declared here, not chosen after results.
* Per-fit gate population APE: **20** fresh random-effect draws per posterior draw. This restores the protocol value
  (deviation D2 of v1/v2 is not repeated).

## Failure handling and verdict (frozen)
* **No retries.** Any exception in design construction (including rank deficiency), sampling, APE computation or
  diagnostics is recorded as a failed replicate, with the exception text, and is never dropped.
* A non-finite R-hat or ESS fails the per-fit gate.
* **Full verdict for a locked registry cell (i–iv): PASS** only if (1) exactly 100 unique replicates with ids 0–99
  are all successful, (2) **every one** passes the per-fit convergence gate, and (3) the three operating criteria hold.
  The operating-criteria result is also reported separately as `operating_criteria_pass` and is not the verdict.
  **Validation PASS** requires all four locked cells to PASS. Real data are authorised only on validation PASS.
* Clinical cells and scenarios v and vi are reported, not gated.
* SBC failures are counted and reported. SBC is diagnostic-only: 10-bin χ² p-values with no cutoff.

## Diagnostics and random streams (named)
* Per fit, for α, γ, τ, existing APE and population APE: R-hat, bulk ESS and **tail ESS** (all reported); the gate uses R-hat and bulk ESS.
* Data seeds `[2026, rep, scenario_idx, domain_idx]`. α calibration: bisection on [−12, 4], 40 steps, 10 datasets per
  probe with seeds `[0, k]` (unchanged validation code). SBC generation `[7, rep]`. Sampler seeds as above.
  Kernel-check seeds as in `kernel_checks_h2.py` (panels `[31, panel_idx]`, reference seed 5, Gibbs seed 3).

## Kernel checks (before the full validation; reported, and they must pass)
v3 against the Gauss–Hermite/random-walk reference on the four small panels in `kernel_checks_h2.py` (|z| < 4 for
the means and SDs of α, γ and τ), and GIG unchanged. These are formal tests in `tests/`.

## Disclosure: evidence already viewed before this amendment
Exploratory kernel-development fits, all on validation-scenario datasets (registry scenarios i, iii and vi, reps 0–1):
6 fits with the rescale move, 6 with the ridge move, and 24 fits of the ridge move at 1000/2000/4000/8000 draws per chain
(`reviews/consult/proto/`; local review record). The schedule was chosen from those 24 fits. ESS_τ grew about
linearly; the worst pilot reached ESS_τ 1140 (R-hat 1.004) at 4 × 8000, a 2.85× margin over 400. Also viewed: a
600-fit bias decomposition with the v2 kernel (section B of the consultation record). The kernel is not retuned on
v3 validation output.

## Cost
About 2.25 ms per sweep at the registry size, so about 81 s per fit plus the APE, run 10 in parallel; the full
validation is estimated at about 6 h.

## Code defects fixed before launch (review round 8)
1. SBC sliced every entry of the sampler output, including v3's scalar `mh_accept`, and would have crashed after all
   simulation fits had run. It now slices draw arrays only, and SBC failures are counted. Regression tests added.
2. The cell `pass` flag had checked only the three operating criteria. It now implements the full verdict above.
   Regression tests cover a failed fit, a missing replicate, a duplicate replicate, and a false or undefined gate.
