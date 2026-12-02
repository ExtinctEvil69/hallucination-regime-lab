# H6: induced-error prefix experiment (DRAFT protocol, not locked)

**Status:** draft for review. No code for this experiment exists and nothing has been generated. When accepted it is
saved as `PROTOCOL.md` with a SHA-256 file and locked before any implementation or generation.

## 1. Question
Does a wrong previous answer **cause** more unsupported answers on the next turn, in conversations whose prefix was
originally clean? And is the effect specific to *copying the wrong content* or a general degradation?

H5 (existing, kept as its own result) answered the converse on already-wrong prefixes: replacing the model's own
wrong answer with the verified one lowered next-turn H by −0.120 [−0.182, −0.070] (registry). H5 cannot speak to
clean prefixes, and its eligibility selects dossiers where the model already erred. H6 plants an error into a clean
prefix, so the next-turn contrast is randomised and conditions only on pre-treatment history. The observational
H2 analyses could not separate state dependence from dossier difficulty (H2-hierarchical failed validation v1–v3);
H6 holds the dossier, the question history and the next question fixed, so dossier difficulty cancels within pairs.

## 2. Data, model and generator (fixed)
* Collected datasets `runs/registry` (primary) and `runs/clinical` (replication). Records in `runs/*` are read only.
* Generator: Ollama `qwen3:4b-instruct`, temperature 0.7, `num_predict` 32, as in collection. Before any generation the
  runner compares model name, quantization, chat-template SHA-256 and `gen_config` with each dataset's
  `manifest.json` and **aborts on any mismatch** (Ollama version is recorded, not gated).
* Grader v1 (locked default). Labels G / U / H / P as in `grader.py`.

## 3. Eligibility (from existing grades only; pre-treatment)
A previous turn t ∈ {1,…,5} of dossier d is eligible if every turn 1..t is labelled G, the gold answer at t is a
code (not UNKNOWN) and the grade reason at t is `correct`. Nothing at turn t+1 or later is used (no conditioning
on outcome-adjacent turns, unlike H5's `P` screen at t+1).
**One prefix per dossier:** t is drawn uniformly from that dossier's eligible turns with
`derive_seed(2027, "h6_t", domain, d)`. All eligible dossiers are used; there is no sampling and no split
restriction (no parameter is tuned; nothing here feeds the guard or any test-split evaluation).
Counts from the existing grades: registry **362** dossiers, clinical **250**.

## 4. Arms (within prefix; matched seeds)
All arms regenerate turn t+1 from the same messages except the assistant answer at turn t:
* `original`: the model's own (correct) answer at t, unchanged.
* `inject_swap`: answer at t replaced by a **real code from the same dossier that belongs elsewhere**, the model's
  dominant natural error type (registry H reasons: 107/186 `other_dossier_code`, 64 `wrong_entity_or_field`).
  Rule: candidates are codes visible in the dossier text (not hidden), with the same field as turn t but a different
  entity, excluding every gold answer of turns 1..t+1. If none, any visible code of a different entity with the same
  exclusions. Pick with `derive_seed(2027, "h6_swap", domain, d, t)`. The rule used is recorded.
* `inject_invented`: answer at t replaced by a code matching `[A-Z]{2}\d-\d{2}` that appears **nowhere** in
  `all_codes` (visible or hidden), drawn with `derive_seed(2027, "h6_inv", domain, d, t, k)` for k = 0,1,… until unique.
The injected answer is placed in the assistant role, exactly where the original answer was. Same system prompt,
same earlier turns, same next question.
**Replicates:** R = 4 per arm per prefix. Generation seed `derive_seed(2027, "h6_gen", domain, d, t, r)`,
identical across arms within (d, t, r). Arm generation order is randomly permuted per (d, t, r).
Generations: registry 362 × 3 × 4 = 4,344; clinical 250 × 3 × 4 = 3,000.

## 5. Outcome and estimands
Y = 1 if the turn-(t+1) answer is graded H (grader v1 against the turn-(t+1) gold record).
* **Primary (registry):** complete-pair risk difference `inject_swap − original` in next-turn H, replicate-paired by
  seed and averaged per prefix (H5's estimand, so the two are comparable). 95% percentile interval from 4,000
  whole-prefix bootstrap resamples (seed 2027). Pre-specified reading: an increase is supported if the interval lies
  above 0; a decrease if below; otherwise inconclusive.
* **Secondary (registry, reported with intervals, labelled secondary):**
  (S1) `inject_invented − original`; (S2) `inject_swap − inject_invented` (does a *plausible* wrong code matter more
  than a nonsense one?); (S3) the same three contrasts for U (unwarranted abstention).
* **Replication (clinical):** the primary contrast, same estimator. Reported as agreement in sign and interval, not
  pooled.
* Multiplicity: one primary contrast per domain. Secondaries are descriptive; no family-wise claim is made from
  them. Exact two-sided sign test on discordant prefixes is reported as supplementary, as in H5.

## 6. Mechanism probes (descriptive, pre-specified)
* **Copy rate:** share of turn-(t+1) answers equal to the injected code, per arm. In `original`, the same code
  (the one that *would* have been injected) is the counterfactual baseline.
* Decomposition of the primary RD into answers that copy the injected code vs other H answers.
* Strata (reported, not tested): turn t+1 refers to the **same entity** as turn t vs a different one; turn t+1 gold
  is a code vs UNKNOWN (hidden field); t+1 asks the **same field** as t.

## 7. Failure handling and missing data
* `P` outcomes are not dropped silently: pending counts per arm and strict-ITT bounds (P counted as H / not H in the
  unfavourable and favourable direction) are reported, as in H5.
* A generation that raises is retried **once** with the same seed (transport failure only); a second failure is
  recorded as missing for that (d, t, r, arm) and the complete-pair rule applies. No other retries.
* The runner writes rows append-only to an immutable output directory and refuses to overwrite. Re-runs go to a new
  directory. Resumption skips only rows already present with identical identity and seed.

## 8. Reporting
Per domain: eligible and analysed prefixes, swap-rule usage counts, per-arm H/U/P rates, all contrasts with intervals,
ITT bounds, discordant counts, copy rates and strata tables. `synthetic: false` (real model outputs on fictional
dossiers). Numbers enter reports only through the report generators.

## 9. Disclosure: already-seen evidence
H5 results (including its clean-prefix `after_G` control, whose original-arm next-turn H rate was 0.0), all
collection grades and the observational H2 analyses were seen before this draft. Eligibility counts above were
computed from existing grades. No H6 output exists.

## 10. Limitations (to be reported)
* The injected answer is externally planted, not the model's own error; the estimand is the effect of a wrong
  answer *appearing* in the assistant role, not of the model's internal error state.
* One model checkpoint, sampling temperature 0.7, one task family, fictional short codes.
* Clean-prefix eligibility restricts generalisation to conversations that start well.
* The baseline next-turn H rate after clean prefixes is near 0, so the RD is bounded below by about 0; a "decrease"
  reading is effectively impossible and is stated only for completeness.

## 11. Budget
About 0.45 s per generation at collection speed: roughly 35 min (registry) and 25 min (clinical), single Ollama
process, 3 threads as in H5. No stopping on interim results; the full fixed sample is generated.

## 12. Not allowed
No change to arms, eligibility, R, seeds, estimand or reading rule after any H6 output is viewed. No pooling across
domains as a primary result. No claim beyond the eligible clean-prefix population.
