# H7 Amendment 1 (DRAFT, not locked): larger sample, two replicates

**Status:** draft for review by both reviewer seats. It amends the locked `PROTOCOL.md`
(SHA-256 `c7c5d0818830d76cfdb03ce4b726a98d8f736fe22cf0c668639016f025765e48`), which stays unchanged on disk. When both
seats approve it, this text is saved as `AMENDMENT_1.md` with a SHA-256 file. The amended protocol is `PROTOCOL.md`
plus `AMENDMENT_1.md`; where they conflict, the amendment governs. No H7 collection, design or generation has
occurred, so this is a pre-data amendment.

## Why (planning evidence, all synthetic and offline)
* `planning/power_v2.json`: under H6-calibrated resampling, about 98% of the per-dossier variance of the swap −
  original difference is between dossiers, and about 2% is replicate noise. Extra replicates have little estimated
  benefit under this calibration; more dossiers do. The variance decomposition is itself uncertain.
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

## Changes (only these)
1. **§1 ids and size.** 6,000 dossiers per domain: ids **300000–305999** in each domain. These overlap no existing
   dossier (same ranges as R2; the R2 preflight scans 300000–305999). Collection command:
   `python3 collect.py --start 300000 --count 6000 --dir runs/h7_<domain> --domain <domain> --design v2 --seed 2026
   --model qwen3:4b-instruct --temperature 0.7 --workers 1`. All R1–R3 rules apply unchanged to the new range.
2. **§5 replicates.** R = 2 per arm per prefix (r = 0–1) in both parts; seeds, namespaces, arm orders and
   permutations are otherwise unchanged.
3. **§8 planning numbers.** Replace with the operating characteristics below; the rules in §6–§7 are unchanged.

Nothing else changes: α = 0.025 per primary, Δ = 0.05, the R8 label table, statement-wise replication, O1, the
estimators, eligibility (including R5), arms, the R11 split, the code and collection binding, and every
failure-handling rule.

## Amended §8: planned size and operating characteristics (planning only; no power claim beyond these figures)
Expected eligible n (median of simulated studies): registry Part A ≈ 2,050, Part B ≈ 4,340; clinical Part A ≈ 2,240,
Part B ≈ 5,000. Probabilities below come from 1,000 simulated studies per cell, both domains simulated independently.
"Both" is joint replication under the locked statement-wise rule.

| Part A (same field), true θ_A | 0 | +0.03 | +0.05 | +0.07 | +0.10 |
|---|---:|---:|---:|---:|---:|
| registry lo > 0 (base) | 0.000 | 0.257 | 0.969 | 0.999 | 1.000 |
| both lo > 0 (base) | 0.000 | 0.087 | 0.947 | 0.999 | 1.000 |
| both, between-dossier variance × 1.5 | 0.000 | 0.000 | 0.290 | 0.963 | 1.000 |
| both, 1% unresolved outcomes | 0.000 | 0.000 | 0.473 | 0.989 | 1.000 |

| Part B (all eligible), true θ_B | 0 | +0.01 | +0.02 | +0.03 | +0.05 |
|---|---:|---:|---:|---:|---:|
| both hi < 0.05, "no increase larger than 0.05" (base) | 1.000 | 1.000 | 0.996 | 0.532 | 0.000 |
| both lo > 0, "increase" (base) | 0.000 | 0.000 | 0.384 | 0.970 | 1.000 |
| both hi < 0.05, between-dossier variance × 1.5 | 1.000 | 1.000 | 0.990 | 0.635 | 0.000 |
| both hi < 0.05, 1% unresolved | 1.000 | 0.987 | 0.461 | 0.000 | 0.000 |

**Sensitivity to unresolved outcomes (P or missing).** Under the locked rule, unresolved outcomes widen the planned-grid
bounds. At the rate H6 actually observed (2 of 7,344 generations ≈ 0.03%; collections 1 of 3,000 and 0 of 1,800 turns),
the loss is negligible: Part A detects +0.05 jointly with probability ≈ 0.93. At 0.3% the joint probability is ≈ 0.87;
at 1% it is ≈ 0.47; at 5% every reading is inconclusive. An unusually high unresolved rate therefore produces
inconclusive results, not false conclusions.

**Grey zones.** For Part B, true effects between about +0.02 and +0.04 can give "increase smaller than 0.05",
"no increase larger than 0.05" or an inconclusive reading. For Part A, effects below about +0.04 are unlikely to be
detected. A fixed budget cannot guarantee a conclusive result.

**Interpretation reminders (wording agreed in review).** Part B tests whether any increase is below the 0.05 margin.
It does not in general answer whether a real effect exists: a small positive effect can coexist with an upper bound
below 0.05. "Extra replicates have little estimated benefit under this calibration", not "replicates never help".

**Budget.** Generation (H6 pace, single request in flight): registry ≈ 2 × 2 × 2,050 + 3 × 2 × 4,340 ≈ 34,200 requests
≈ 3.0 h; clinical ≈ 2 × 2 × 2,240 + 3 × 2 × 5,000 ≈ 39,000 ≈ 3.6 h. Collection: 36,000 turns per domain. This was
measured only at two workers (≈ 0.45 s per turn); at one worker it is unmeasured and estimated at up to ≈ 9 h per
domain. Total ≈ 25 h, possibly more. There is no top-up and no change of rules if realised n differs.

## Review and lock requirements
Both reviewer seats must approve this amendment **and** the matching code change (`IDS` → 300000–305999, `R` → 2,
the collection command and any test updates), bound by hash, before any collection.
