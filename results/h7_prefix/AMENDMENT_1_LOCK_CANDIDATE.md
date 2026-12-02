# H7 Amendment 1 (LOCKED): larger sample, two replicates

**Status:** LOCKED after review round 24 (both reviewer seats). It amends the locked `PROTOCOL.md` (SHA-256 `c7c5d0818830d76cfdb03ce4b726a98d8f736fe22cf0c668639016f025765e48`), which stays byte-identical on disk. The drafts are kept as `AMENDMENT_1_DRAFT.md` (revision 1) and `AMENDMENT_1_DRAFT_r2.md` (revision 2); this text differs from revision 1 only by the round-23 edits E1–E9, the optional `power_v4` disclosure bullet, the round-24 edits L1–L6 and this status block. Its SHA-256 is in `AMENDMENT_1.sha256`. The amended protocol is `PROTOCOL.md` plus `AMENDMENT_1.md`; where they conflict, the amendment governs. Every H7 record that stores the protocol hash (collection environment records, design files, run manifests, `h7_results.json`) also stores the amendment hash, and the coordinator aborts if either differs. No H7 collection, design or generation had occurred when this amendment was locked.

## Why (planning evidence, all synthetic and offline)
* `planning/power_v2.json`: under H6-calibrated resampling, about 98% of the per-dossier variance of the swap −
  original difference is between dossiers, and about 2% is replicate noise. Extra replicates have little estimated
  benefit under this calibration; more dossiers do. The variance decomposition is itself uncertain. This uncertainty does not affect the choice against the locked design: at the same generation cost, 6,000 dossiers with R = 2 are never less precise than 3,000 with R = 4, whatever the split, because the variance of the mean is (σ_b² + σ_w²/2)/(2n) versus (σ_b² + σ_w²/4)/n and the empirical-Bernstein second-order term halves with n. The R = 2 jobs are exactly the r = 0–1 jobs of the locked design.
* `planning/power_v3.json` and `planning/power_v3_unresolved.json` simulate the exact locked decision procedure. This
  includes per-dossier planned-grid bounds, the 97.5% empirical-Bernstein robust interval, the Part A rule, the
  Part B labels and both-domain replication. The simulations draw uncertain yields (Beta from H6 eligibility counts)
  and a fresh bootstrap of the H6 dossier pool in every simulated study (variance uncertainty). They also include
  unresolved outcomes and inflated between-dossier variance. Collected and analysed (eligible) counts are reported
  separately.
* Under the locked design (3,000 collected per domain, 4 replicates), Part A detects a same-field increase of +0.05
  with probability ≈ 0.27 in registry and ≈ 0.12 in both domains. Part A's motivating H6 estimate (+0.145 from 64
  post-hoc-selected dossiers) is likely inflated, so the locked design risks missing a meaningful effect.
* `planning/power_v1.json` is invalid: its parametric calibration reproduced about 1% of the H6 variance. It is kept
  for provenance only.

## Disclosure (post-lock, pre-data)
* All planning files were created after `PROTOCOL.md` was locked, from saved H6 rows and synthetic simulation only; no H7 data exist. `plan_h7_power.py` now writes `power_v2.json`; the earlier code that wrote the invalid `power_v1.json` was overwritten and is not kept. `plan_h7_power_v3.py` writes `power_v3.json`. `power_v3_unresolved.json` is written by no script: it was produced in memory by `rng = numpy.random.default_rng(20282)` followed, for m = 0.0003, 0.001, 0.003 in this order, by `design_oc(rng, pools, 6000, 2, m, 1.0, [0.05, 0.07], [0.0, 0.01, 0.02])` from `plan_h7_power_v3.py` (reproduced exactly in review 23). No planning file is overwritten.
* The other reviewer seat's planning consultation that recommended this option and requested these stress tests is saved under `reviews/consult/` before this amendment is locked.
* The output of the post-hoc question-level H6 breakdown (`results/h6_questions_exploratory_v1/`) was not viewed by the maintainer before this amendment was drafted. No element of this amendment was chosen in response to it.
* (Optional item of review 23, added in revision 2.) `plan_h7_power_v4.py` writes `planning/power_v4.json` (seed 20283, 1,000 studies per cell), saving the independent reviewer's corrected and additional stresses (§2 and appendix of review 23). It reproduces the numerical "Model dependence" figures below within Monte Carlo error; the case "confined to same-item prefixes" is a zero effect in the subset and is not simulated.

## Changes (only these)
1. **§1 ids and size.** In §1, "300000–302999" is replaced by "300000–305999" in all three places (the id range, the preflight range and "The id set is exactly … per domain"), and `--count 3000` by `--count 6000` in the collection command. All R1–R3 rules apply unchanged to the new range, including at most three resumes (four invocations) per domain. The §1 bullet "Disclosure for planning" is replaced by: "**Disclosure for planning:** the sample size was chosen from the synthetic operating characteristics in `planning/power_v3.json` and `planning/power_v3_unresolved.json`, which resample H6's per-dossier outcomes, and from H6's eligibility and same-field yields (registry 72% / 34%, clinical 83% / 37%)."
2. **§5 replicates.** R = 2 per arm per prefix (r = 0–1) in both parts; seeds, namespaces, arm orders and
   permutations are otherwise unchanged.
3. **§8 planning numbers.** Replace with the operating characteristics below; the rules in §6–§7 are unchanged.
4. **§1 and §5: interrupted collection invocations (pre-data clarification).** A bracketed invocation that does not return 0 counts towards the four invocations of R3 and may be followed only by identical-command resumes. The §5 requirement that each collection manifest be `finished` is met when every collector completion recorded in the manifest (the top-level `finished` of the run that created it and each `resume_history` entry) lies inside the bracket of exactly one invocation that returned 0, each invocation that returned 0 contains exactly one such completion, and the last invocation returned 0. A domain's collection is void (R1), kept as an immutable record and not repaired if any invocation leaves a pre record without a post record, a failing post record, or a `.collect.lock` still present after its post record was written, or if the fourth invocation does not return 0.

Nothing else changes: α = 0.025 per primary, Δ = 0.05, the R8 label table, statement-wise replication, O1, the
estimators, eligibility (including R5), arms, the R11 split, the code and collection binding, and every
failure-handling rule other than the clarification in Change 4.

## Amended §8: planned size and operating characteristics (planning only; no power claim beyond these figures)
Expected eligible n (median of simulated studies): registry Part A ≈ 2,050, Part B ≈ 4,340; clinical Part A ≈ 2,240,
Part B ≈ 5,000. Probabilities below come from 1,000 simulated studies per cell, both domains simulated independently.
"Both" is joint replication under the locked statement-wise rule.

| Part A (same field), true θ_A | 0 | +0.03 | +0.05 | +0.07 | +0.10 |
|---|---:|---:|---:|---:|---:|
| registry lo > 0 (base) | 0.000 | 0.257 | 0.969 | 0.999 | 1.000 |
| both lo > 0 (base) | 0.000 | 0.087 | 0.947 | 0.999 | 1.000 |
| both, 1% unresolved outcomes | 0.000 | 0.000 | 0.473 | 0.989 | 1.000 |

| Part B (all eligible), true θ_B | 0 | +0.01 | +0.02 | +0.03 | +0.05 |
|---|---:|---:|---:|---:|---:|
| both hi < 0.05, "no increase larger than 0.05" (base) | 1.000 | 1.000 | 0.996 | 0.532 | 0.000 |
| both lo > 0, "increase" (base) | 0.000 | 0.000 | 0.384 | 0.970 | 1.000 |
| both hi < 0.05, 1% unresolved | 1.000 | 0.987 | 0.461 | 0.000 | 0.000 |

Monte Carlo standard error per cell is at most 0.016. The "between-dossier variance × 1.5" cells of `power_v3.json` are invalid and are not quoted: clipping to [−1, 1] lowered the realised effect (Part A nominal +0.05 → +0.039) and, for Part B, removed almost all of the inflation (realised × 1.02–1.07). They are kept for provenance.

**Model dependence** (independent reviewer's checks, review 23 §2 and appendix, saved as `planning/power_v4.json`; see Disclosure). The tables hold the per-dossier variance fixed at its H6 value whatever the effect. With Part A variance correctly inflated to about 1.4 times, joint Part A detection is ≈ 0.74 at +0.05 and ≈ 0.99 at +0.07. Under a binary mechanism in which the variance grows with the effect, the Part A figures are conservative (joint ≈ 0.97 at +0.05), but the Part B figures are optimistic: joint "no increase larger than 0.05" is ≈ 0.95 at +0.02 and ≈ 0.29 at +0.03, and joint "increase" is ≈ 0.34 at +0.02. Joint probabilities assume equal absolute effects in both domains: if the clinical Part A effect is half the registry effect (+0.05 vs +0.025), joint detection is ≈ 0.15. The O1 different-entity follow-up (≈ 52% of registry and ≈ 63% of clinical Part A dossiers) has joint lo > 0 of ≈ 0.23 at a uniform +0.05 and ≈ 0.91 at +0.07, and ≈ 0 if the effect is confined to same-item prefixes; a non-significant O1 is not evidence against propagation.

**Sensitivity to unresolved outcomes (P or missing).** Under the locked rule, unresolved outcomes widen the planned-grid
bounds. At the rate H6 actually observed (2 of 7,344 generations ≈ 0.03%; collections 1 of 3,000 and 0 of 1,800 turns),
the loss is negligible: Part A detects +0.05 jointly with probability ≈ 0.93. At 0.3% the joint probability is ≈ 0.87;
at 1% it is ≈ 0.47; at 5% every Part B reading, and almost every Part A reading at effects up to +0.07, was inconclusive (Part A still detected +0.10 jointly with probability ≈ 0.60). The expected widening per dossier is twice the unresolved rate whatever R is; With 1% unresolved outcomes, R = 4 instead of 2 changed the joint figures by at most ≈ 0.05, about two Monte Carlo standard errors (`planning/power_v4.json`: Part A at +0.05, 0.494 with R = 2 and 0.485 with R = 4; Part B "no increase larger than 0.05" at +0.02, 0.477 and 0.523). Because the bounds hold whatever the reason an outcome is unresolved, a high unresolved rate lowers the chance of a conclusive reading but does not raise the error rates above α.

**Grey zones.** For Part B, true effects between about +0.02 and +0.04 can give "no increase larger than 0.05", "increase smaller than 0.05" or "increase"; with the base calibration the half-width is about 0.02 and "inconclusive" almost never occurs, but it becomes common with 1% or more unresolved outcomes or if the variance grows with the effect. For Part A, effects below about +0.04 are unlikely to be
detected. A fixed budget cannot guarantee a conclusive result.

**Interpretation reminders (wording agreed in review).** Part B tests whether any increase is below the 0.05 margin.
It does not in general answer whether a real effect exists: a small positive effect can coexist with an upper bound
below 0.05. "Extra replicates have little estimated benefit under this calibration", not "replicates never help".

**Budget.** Generation (H6 pace, single request in flight): registry ≈ 2 × 2 × 2,050 + 3 × 2 × 4,340 ≈ 34,200 requests
≈ 3.0 h; clinical ≈ 2 × 2 × 2,240 + 3 × 2 × 5,000 ≈ 39,000 ≈ 3.6 h. Collection: 36,000 turns per domain. At two workers it took 0.45 s per turn (1,358 s for 3,000 and 833 s for 1,800 turns); at one worker it is unmeasured and is expected to take between ≈ 4.5 h and ≈ 9 h per domain. Total ≈ 16–25 h, possibly more. The R1 environment checks and the R3 limit of four invocations per domain apply unchanged to these longer runs, so the coordinating machine must not sleep and the server must not update during collection; a mismatch voids that domain's collection as in R1. There is no top-up and no change of rules if realised n differs.

## Review and lock requirements
Both reviewer seats must approve this amendment and the matching code change, bound by SHA-256, before any collection. The code change: (i) `IDS = range(300000, 306000)` and `--count 6000`; (ii) R = 2 for H7 designs, recorded in each design file, with `planned_jobs`, `contrast` and every other replicate loop reading R from the design (`design["replicates"]`), not from a module constant, so that the §10 H6 regression still reproduces every `h6_results.json` value from H6 rows (R = 4) without monkeypatching; (iii) `AMENDMENT_1.md`'s SHA-256 checked and recorded wherever `PROTOCOL.md`'s is. Required tests: the H6 regression passes unchanged; an H7 design has exactly two replicates per arm per prefix and its jobs (seeds, arm orders) equal the r = 0–1 jobs of the same design built with R = 4; analysis of an R = 2 fixture uses only r ∈ {0, 1} and refuses rows with r = 2; the id-range preflight rejects a manifest id 305999 and accepts 306000; a changed amendment hash aborts collection, design building and generation.
