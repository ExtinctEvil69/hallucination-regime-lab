# Identifiability map for H2 (LOCKED protocol, revision 3)

**Status:** LOCKED on 2026-11-25 after review round 5 (accepted with no remaining blockers). It was locked
before any execution code was written or run. Revision history: Revision 2 addressed review round 3; revision 3 addresses round 4 (shard identity, arm-B
calibration, wording of the 0.10 rationale, arm-B execution order). No grid cell has been
simulated. Once accepted, this text is saved as `PROTOCOL_identifiability.md` and locked before any execution.

## Question (bounded)
Where does **this fixed model** appear practically estimable, i.e. able to separate dependence on the previous
answer (γ) from persistent dossier difficulty (τ)? The scope is the design factors below. The locked
H2-hierarchical model failed validation (v1 and v2, `STATUS_v1.json`, `STATUS_v2.json`). This map is not a
general identifiability result, not a rescue of H2 and not authorisation to analyse the collected data.

## Model, including the T = 12 extension (locked)
The v2 kernel with the locked priors: α ~ N(0, 2.5²), γ ~ N(0, 1), other coefficients N(0, 1), τ ~ HalfNormal(1).
Chains: 4 × (1000 + 1000) in every cell, never extended for any cell. For a conversation of length T, the outcome
turns are 2..T. The design is the current `build_design` generalised over T:
* turn dummies for 3..T (reference turn 2);
* current and lagged question type (prior_ref, ambiguous, missing; reference lookup), current and lagged
  evidence and distractor (standardised), and same_entity / same_field;
* CRE terms: y_n1, plus dossier means over turns 2..T of every time-varying non-turn regressor (standardised);
* rank check enforced on every fitted design (a rank failure is a fit failure);
* APEs averaged over observed turns 2..T. The population APE uses **20** fresh random-effect draws per posterior draw.
**Regression requirement:** with T = 6 the generalised code reproduces the current design matrix exactly
(tested before execution).

## Question plans and nesting (synthetic, fictional)
Plans come from `make_dossier` (registry domain, `base_seed = 2026`) with `n_turns = 12`, dossier ids
100000–101999, so they never overlap collected dossiers. **Nesting:** N = 500 uses ids 100000–100499 (the first
500 of the N = 2000 set). T = 6 uses the first six turns of the same 12-turn plans. Data-generating question-type
effects: lookup 0, prior_ref 0.5, ambiguous 0.3, missing 1.2. Turn effects are flat.

## Grid (locked) and cell order
| factor | levels |
|---|---|
| target event prevalence π | 0.06 (observed registry), 0.15 |
| dossiers N | 500, 2000 |
| turns T | 6, 12 |
| true γ | 0, 1 |
| true τ | 0, 1.5 |
Cell index = lexicographic order over (π, N, T, γ, τ) in the order listed (0..31).
**α calibration (per cell):** bisection on [−12, 4], 40 steps; each probe averages 10 simulated datasets with
seeds `[4049, 0, cell_index, k]`. The achieved prevalence over the cell's replicates is reported. A cell whose mean
achieved prevalence differs from the target by more than 10% (relative) is flagged.
**Replicates:** 100 per cell (3,200 fits), with replicate seeds `[4049, 1, cell_index, rep]`.

## Mechanistic arm (initial-condition generation rule), locked
Restricted to **τ = 1.5** cells at π = 0.06, N = 500, T = 6, γ ∈ {0, 1}. When τ = 0 the two rules coincide.
* Arm A = the matching grid cells (reused, not rerun).
* Arm B: the turn-1 answer is generated **without** dossier difficulty: logit P(y_1 = 1) = α_1 + q(qtype_1). Turns 2..T
  are unchanged. **Calibration (deterministic):** for each γ cell, let r_A be the aggregate turn-1 H rate of arm A
  over its 100 completed replicates. Solve mean_i expit(α_1 + q(qtype_i1)) = r_A over the N = 500 first-turn plans
  by 40-step bisection on [−12, 4]. Record α_1, r_A, the solved probability mean, and the achieved turn-1 rate
  over arm B's replicates. Seeds `[4049, 2, γ_index, rep]` (γ_index 0 for γ = 0, 1 for γ = 1); 100 replicates per
  cell (200 extra fits). Arm B runs after the grid, **replicate-major round-robin over its two γ cells**, and
  completion is reported per arm and cell.
**Estimand:** the total effect of the initial-condition generation rule on the operating characteristics
(B minus A, with simulation SEs). It does not attribute a specific share of the bias to the CRE approximation.
H, turn-1 H and H→H counts are reported per arm.

## Per-fit records and execution order
Each fit is written as its own immutable shard (`exclusive_write_json`) under
`results/identifiability/shards/<arm>_<cell>_<rep>.json`, where arm ∈ {`grid`, `mechB`}. Grid cells use cell
index 0..31; arm-B cells use `g0` and `g1` for γ = 0 and γ = 1. Execution is **replicate-major round-robin**
(rep 0 for all cells, then rep 1, …), so a timeout leaves a balanced set of replicates. The summary is rebuilt from
shards only.

## Reported per cell (all cells)
n_success and n_failed; over successful fits: mean bias of γ (simulation SE), RMSE, 95% interval coverage and
mean width, wrong-sign or false exclusion of 0, and **APE bias on the probability scale** (existing-dossier
APE minus its true value under the data-generating process). Convergence: for each of α, γ, τ,
existing APE and population APE, the fraction of fits with R-hat ≤ 1.01 and with bulk ESS ≥ 400, plus median
bulk and tail ESS. Also the fraction of fits that pass the full gate (failed fits count as not passing), median τ̂,
and mean H and H→H counts. Binomial quantities carry Wilson 95% intervals.

## Labels (descriptive; locked)
Criteria: (a) |bias of γ| ≤ 0.10; (b) coverage ≥ 0.90; (c) wrong/false exclusion ≤ 0.05; (d) full-gate fraction
≥ 0.90. Each criterion has a 95% simulation interval: bias ± 1.96 SE, and Wilson intervals for the proportions.
* **informative:** every criterion's interval lies entirely on the passing side;
* **not informative:** at least one criterion's interval lies entirely on the failing side;
* **indeterminate:** otherwise;
* **incomplete:** more than 5% of fits failed, or the timeout left fewer than 100 replicates. No other label applies.
**Why 0.10:** the smallest dependence of substantive interest is fixed at γ = 0.5 (odds ratio 1.65). A log-odds
error of 0.10 (odds ratio 1.105) is 20% of that minimum effect. This is a judgement that it is the largest
resolution error acceptable for an exploratory map, not a guarantee: a −0.10 bias can still move an effect of 0.5
below 0.5. The 0.05 and 0.20 sensitivity tables are pre-specified and reported without changing the primary label.

## Budget and stopping
Measured single-core cost of one 4 × 2000 v2 fit: about 10 s (N 500, T 6), 17 s (500, 12), 27 s (2000, 6) and
56 s (2000, 12). The ~1.6× population-APE overhead and the ~1.7× slowdown from 10 workers observed in the v2 run
give an estimate of **about 7 h** for the grid plus about 20 min for arm B. **Hard stop at 12 h.** On stop, the
completed shards are summarised and the cells are labelled per the rules above (balanced by the round-robin order).

## Not allowed
No model or prior change chosen from this map is applied to collected data without a new, separately reviewed
amendment and full re-validation. No test-split data are used. Nothing here is causal; the randomised prefix
experiment is the causal route.
