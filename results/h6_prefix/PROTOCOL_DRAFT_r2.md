# H6: induced-error prefix experiment (DRAFT protocol, revision 2, not locked)

**Status:** draft for review. Revision 2 applies the six required edits of review round 12 (A6.1–A6.6); revision 1
is kept as `PROTOCOL_DRAFT_r1.md`. No H6 code exists and nothing has been generated. When accepted this text is saved
as `PROTOCOL.md` with a SHA-256 file and locked before any implementation or generation.

## 1. Question and interpretation
Does presenting a **wrong code in the assistant's previous answer** cause more unsupported answers on the next turn,
in conversations whose prefix was originally clean? Is any effect carried by **copying the planted code** or by other
errors?

This is a controlled intervention on the text of one assistant message in a fixed context. It estimates the effect of
showing a specified wrong code instead of the original correct one. It does **not** intervene on an internal
hallucination state, and a non-copying error is not by itself evidence of a persistent latent state. Every prefix
receives every arm; randomisation concerns prefix selection, the injected content and execution order. Shared seeds
are a variance-reduction coupling, not a guarantee of identical token-level randomness across different prompts.

**Relation to H5 (kept unchanged as its own result).** H5 corrected the model's own natural errors in already-wrong
prefixes; H6 plants errors in clean prefixes. They share an estimator *form*, not a population, and are not two
directions of one causal effect. H5's headline interval is its **Bayesian-bootstrap** interval; when shown together,
like interval methods are compared and the method is labelled. The H5 headline is not revised.

## 2. Data, model and generator (fixed)
* `runs/registry` (primary) and `runs/clinical` (replication), read only. All splits are used: H6 tunes nothing and
  feeds no detector, guard or test-split evaluation.
* Request body exactly as `OllamaGenerator.chat`: model `qwen3:4b-instruct`, `think: false`, `stream: false`,
  `logprobs: true`, `top_logprobs: 20`, `keep_alive: "30m"`, options `temperature 0.7`, `num_predict 32`, `seed`.
  Timeout 120 s.
* **Generator binding (fail closed).** Before any generation the runner (i) compares model name, quantization
  (Q4_K_M), chat-template SHA-256 and `gen_config` with each dataset's `manifest.json`; (ii) reads the current model
  digest from `/api/tags` and requires it to equal the frozen H6 digest
  `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`; (iii) records the Ollama version and
  `OLLAMA_NUM_PARALLEL`. Any mismatch, error, or empty/absent value aborts before generation. The same check runs on
  every resume. **Disclosure:** both collection manifests have an empty model digest, so these checks match recorded
  *metadata* only; identity with the historical collection weights is unknown. Within H6 the digest is frozen.
* Grader v1 (locked default). Labels G / U / H / P as in `grader.py`.

## 3. Eligibility and prefix selection (fixed pre-treatment records)
Inputs: the collected grades and gold records (fixed before H6). A previous turn t ∈ {1,…,5} (one-based) of dossier
d (integer `dossier_id`) is eligible if every turn 1..t is labelled G, gold at t is a code (not UNKNOWN), and the grade
reason at t is `correct`. The next question and its gold record are predetermined design information and may be used
to avoid collisions (§4). The collected answer or grade at t+1 or later is **never** used.
**One prefix per dossier.** Let E_d be the eligible turns sorted ascending. With
`rng = numpy.random.default_rng(derive_seed(2027, "h6_t", domain, d))`, t_d = `E_d[rng.integers(len(E_d))]`.
**Frozen design file.** Before any generation, a design builder writes `design_<domain>.json` (exclusive creation,
SHA-256 recorded) listing every selected (d, t_d), both injected codes, the rule used, the strata variables and the
NumPy version. All counts in reports are generated from this file. Review-time checks found 362 registry and 250
clinical eligible dossiers (1,188 and 846 eligible turns); the design file is authoritative.

## 4. Arms and their exact construction
Canonical arm list: `["original", "inject_swap", "inject_invented"]`. Only the assistant message at turn t differs.
* `original`: the collected answer at t. The builder asserts it equals the gold code exactly (bare code); otherwise
  design failure (§4.4).
* **4.1 `inject_swap`.** Visible codes are the `all_codes` entries whose key is not in `gold["hidden"]` and whose code
  appears in a record row (`raw["rows"]`) of the owning entity; ownership comes from the saved `entity:field` keys,
  never from a regex scan of the prompt (which contains the example `AB3-41`). Candidates: visible codes with the
  same field index as gold turn t and a different entity, excluding every gold answer of turns 1..t+1. Deduplicate,
  sort, and pick `cands[default_rng(derive_seed(2027, "h6_swap", domain, d, t)).integers(len(cands))]`. Fallback (if
  empty): visible codes of a different entity, any field, same exclusions, same selection rule. The rule used is
  recorded.
* **4.2 `inject_invented`.** For k = 0, 1, …, 999: with `rng = default_rng(derive_seed(2027, "h6_inv", domain, d, t, k))`,
  draw two letters `rng.integers(26, size=2)` (A–Z), one digit `rng.integers(10)` and one integer `rng.integers(100)`
  formatted as two digits, giving `LLD-DD`. Accept the first code that is not an `all_codes` value (visible or hidden)
  and does not occur in any message text to be sent (system prompt including its example, questions, answers). One
  invented code per prefix, fixed across its replicates.
* **4.3 Replacement and assertions.** The replacement is the bare code with nothing added. The builder asserts: both
  injected codes grade H against gold turn t; each differs from the original answer and from every excluded gold
  answer; all other message bytes are identical to the `original` arm.
* **4.4 Design failure.** If no swap candidate exists after the fallback, no invented code is found within k ≤ 999, or
  any assertion fails, the builder aborts before any generation and the case goes to review. No dossier is dropped
  and no t is redrawn silently.
* **Rationale (narrowed).** Natural registry errors include 107 `unsupported_assertion:other_dossier_code` and 64
  `wrong_entity_or_field` of 186 H labels, which motivates studying in-dossier code misuse. They do **not** show that a
  same-field/different-entity swap is the dominant natural subtype: the largest category arises when the requested
  field is absent, whereas H6 eligibility requires a supported answer at t.

## 5. Replicates, seeds and execution
R = 4 (r = 0–3) per arm per prefix, a fixed budget, not a power calculation. Generation seed
`derive_seed(2027, "h6_gen", domain, d, t, r)`, identical across arms. Arm order per (d, t, r) is the canonical list
permuted by `default_rng(derive_seed(2027, "h6_order", domain, d, t, r)).permutation(3)`. Jobs run in dossier order,
then r, then the permuted arms. Three client threads send requests to one Ollama server; each request carries its
own complete message list. Planned order, request start/end times and attempt counts are recorded per row.
Planned generations: registry 362 × 3 × 4 = 4,344; clinical 250 × 3 × 4 = 3,000 (design file authoritative).

## 6. Outcome, targets and estimators
Y = 1 if the turn-(t+1) answer is graded H. For arm outcome o ∈ {G, U, H, P, missing}.
* **Targets.** Dossier-uniform causal target: θ_ab = mean over eligible d of E_{t∼U(E_d)} E[Y_a − Y_b | d, t]
  (expectation over generation randomness). Reported target: θ̃_ab, the same with t fixed at the realised t_d.
  Inference is about θ̃_ab; θ_ab equals it in expectation over the prefix draw.
* **Complete-pair estimator (H5 form).** For contrast a − b, C_d = replicates with both outputs graded G/U/H.
  δ_CP = mean over d with |C_d| > 0 of [mean over r ∈ C_d of (1{H_a} − 1{H_b})]. Its usable population is
  contrast-specific; it is a resolved-pair contrast, not necessarily θ̃.
* **Planned-grid identification bounds.** Every planned (d, t_d, r, arm) is enumerated, including all-missing prefixes.
  Each arm outcome gets [L, U]: H → [1, 1]; G or U → [0, 0]; P or missing → [0, 1]. Pair bounds for a − b are
  [L_a − U_b, U_a − L_b]. Average the four planned replicates within d, then all planned dossiers: [B_lo, B_hi]. The
  same construction gives U-outcome bounds with the indicator 1{U}.

## 7. Inference and reading rule (sparse-safe)
Dossiers are the independent units. For a prefix-level quantity X_d ∈ [−1, 1] over n dossiers, the 95% **empirical
Bernstein** interval (Maurer & Pontil 2009, two-sided, α = 0.05) is
mean(X) ± [ sqrt(2 V ln(4/α) / n) + 14 ln(4/α) / (3(n − 1)) ], V the unbiased sample variance, clipped to [−1, 1].
It is valid in finite samples for bounded variables and does not degenerate when most X_d are 0.
* **Primary interval (registry, `inject_swap − original`):** the *robust interval* [lo, hi], where lo is the empirical
  Bernstein lower limit applied to the per-dossier lower bounds (X_d = lower bound of d) and hi the upper limit applied
  to the per-dossier upper bounds, all planned dossiers. With no P or missing outcomes it equals the empirical
  Bernstein interval of δ_CP.
* **Reading:** an increase is supported if lo > 0; a decrease if hi < 0; otherwise inconclusive. **No absence or
  equivalence claim** is made from any interval, in particular from a degenerate one.
* **Descriptive only:** δ_CP with its empirical Bernstein interval, whole-dossier percentile bootstrap (4,000,
  seed 2027) and Bayesian bootstrap intervals. A bootstrap interval with fewer than 5 discordant dossiers is flagged
  `sparse_unreliable`. The exact two-sided sign test on dossiers with δ_d ≠ 0 (better: δ_d < 0; worse: δ_d > 0; ties
  excluded and counted) tests directional imbalance among non-zero prefix effects, not equality of mean RD.
* Rationale for not using Hoeffding (review suggestion): its radius at n = 362 is 0.143, too wide to detect plausible
  effects; empirical Bernstein keeps finite-sample validity with a variance-adaptive radius.

## 8. Claims, secondaries and multiplicity
* **Primary scientific claim:** registry `inject_swap − original` only.
* **Replication:** clinical, same contrast and rule. "Replicated" only if the clinical robust interval also has
  lo > 0. Same sign or overlapping intervals alone are not replication. No success is declared because either domain
  succeeds.
* **Secondary (pointwise, descriptive; empirical Bernstein and bootstrap intervals):** registry and clinical
  `inject_invented − original`, `inject_swap − inject_invented`, and the three U contrasts. No family-wise claim.

## 9. Mechanism probes and strata (descriptive, frozen)
* `copy_c(answer) = 1` iff the stripped, uppercased answer equals code c exactly.
* **Decomposition** on the exact complete-pair set and weights of each contrast:
  1{H} = 1{H ∧ copy_c} + 1{H ∧ ¬copy_c}, with c = the swap code for `inject_swap − original` and the invented code for
  `inject_invented − original` (so `original` has two counterfactual copy baselines). Component differences sum
  exactly to δ_CP. "Other H" is descriptive, not an identified mediated effect or proof of general degradation.
* Raw copy rates per arm are reported separately (a multi-code answer can be P).
* **Strata** from saved identifiers: same entity at t+1 as at t; same field at t+1 as at t; gold at t+1 is a code vs
  UNKNOWN. Per stratum: dossier counts, per-arm rates and δ_CP; empty cells shown as empty. No subgroup tests.

## 10. Failures, missing data, provenance and resume
* Retriable (once, same seed): `URLError`, `ConnectionError`, socket timeout (120 s), HTTP 5xx. A timeout is recorded
  as such. A second failure is a terminal `missing` row. Empty or malformed model text is graded P, never retried.
* **Rows.** One JSON row per (domain, d, t, r, arm), published by exclusive atomic creation (temporary file + hard link)
  in the run directory. Each row records identity, seed, attempt count, planned order position, request times,
  protocol SHA, implementation SHA (runner + intervention module), design-file SHA, SHA of the full message list,
  injected code, request body options, model digest, answer text, label and reason.
* **Resume** uses the same run directory. An existing row is validated (identity and every digest); valid rows,
  including terminal `missing`, are never regenerated; any mismatch aborts. A new run directory is a new run.
  Single writer: an exclusive lock file; a stale lock needs manual review. No interim analysis: the full fixed
  sample is generated, then analysed once.

## 11. Reporting
Per domain: eligible and analysed dossiers, swap-rule counts, per-arm H/U/P/missing counts, all contrasts with the
intervals above, planned-grid bounds, discordant counts, copy rates, decomposition and strata tables. Numbers enter
reports only through report generators reading the design file and rows. `synthetic: false` (real model outputs on
fictional dossiers).

## 12. Disclosure of already-seen evidence
Seen before this draft: H5 results, all collection grades, the observational H2 analyses, and review-time eligibility
counts. H5's clean-prefix control (`after_G`, original-arm next-turn H = 0.0) used a **different** selection (no H or
P anywhere in the collected conversation, not all-G prefixes), so it is not an estimate of the H6 baseline and no
power claim follows from it. No H6 output exists.

## 13. Limitations
Planted, not self-generated, errors; one model checkpoint (historical digest unknown), temperature 0.7, one task family
and fictional short codes; clean-prefix eligibility limits generalisation; the empirical Bernstein interval is
conservative, so small effects may be inconclusive.

## 14. Budget
About 0.45 s per generation at collection speed: roughly 35 min (registry) and 25 min (clinical). No stopping on
interim results.

## 15. Not allowed
No change to arms, eligibility, R, seeds, construction, estimands, interval method or reading rule after any H6
output is viewed. No pooling across domains as a primary result. No claim beyond the eligible clean-prefix population.
