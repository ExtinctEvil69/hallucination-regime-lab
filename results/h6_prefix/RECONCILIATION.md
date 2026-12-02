# H6 implementation: reconciliation of review findings before generation

Written 2026-11-30, before any production design file or generation existed. The locked protocol
(`PROTOCOL.md`, SHA-256 `47906235…838b`) and every scientific choice are unchanged by everything below.

## Approved implementation (generation is authorised only with exactly these bytes)
| File | SHA-256 |
|---|---|
| `results/h6_prefix/PROTOCOL.md` | `47906235c918fea064ead0bceaf6c37721cb4d0d7d8deab1df0f9c62918f838b` |
| `regime_lab/evaluation/h6_prefix.py` | `344bfc0eb257272a78e0ed9eed9721b7d934bad71b1ab427a191c1ed77957ddb` |
| `run_h6.py` | `ce69cef900b3a54585f1c1ed03a7da98ff1b34b16bd26ec50bf89afeb5b7bec2` |
| `tests/test_h6_prefix.py` | `d3dbc9d74308799caa0359858abc7d3bc54fe9c49460d18d6002fdd9fff7f9e2` |

Review sequence: round 15 NO-GO (A1–A8); round 16 GO after fixes (A1, A2, A4, A6–A8 accepted; F1, F2 required);
round 17 GO after fixes (F2 accepted; one F1 filename case required); round 18 **GO** bound to the hashes above.
Offline verification at approval: full suite 277 passed; H6 suite 116 passed; validation tests pass under `python3 -O`.

## Findings, repairs, tests, confirmation
| Finding | Repair | Regression tests (`tests/test_h6_prefix.py`) | Confirmed |
|---|---|---|---|
| A1 cross-domain dispatch; uncertain request in one domain did not block the other | `Coordinator`: one `SERVER_LOCK` for any H6 invocation; cross-domain unresolved-attempt gate; durable clearance records; allowance never restored | `test_competing_domain_invocations_cannot_both_dispatch`, `test_competing_threads_cannot_both_hold_the_server_lock`, `test_uncertain_attempt_in_one_domain_blocks_the_other` | round 16 |
| A2 journal directories not durable before dispatch | `durable_mkdir` (parent and directory fsync, concurrent-create safe) before any dispatch and inside the publisher | `test_no_dispatch_after_any_durability_failure` | round 16 |
| A3 incomplete/mismatched attempt records accepted | `validate_attempt` (exact schema and bindings) + **F1** whole-journal `preflight_run` before clearance or dispatch, `fullmatch` names, duplicate-ordinal rejection, full per-job inventory | `test_malformed_attempts_block_dispatch`, `test_unreadable_attempt_record_blocks_resume`, `test_f1_*`, `test_validate_attempt_rejects_suffixed_names`, `test_newline_suffixed_journal_names_stop_before_dispatch_or_clearance`, `test_preflight_rejects_duplicate_parsed_ordinal_directly` | rounds 16–18 |
| A4 design not bound to inputs; silent dossier loss | manifest-`ids` inventory; record identity checks; all eligibility inputs hashed; exact in-memory rebuild compared before dispatch, on resume and at load | `test_builder_rejects_incomplete_or_mismatched_inventory`, `test_stale_or_inconsistent_design_stops_before_dispatch`, `test_input_change_after_design_publication_stops`, `test_runtime_version_change_stops` | round 16 |
| A5 rows/analysis did not establish one valid row per planned job | `validate_row` + **F2** history state machine bound to journal starts; `load_run` exact planned row set; analysis requires exact job identities and both domains | `test_incomplete_row_is_rejected`, `test_mutated_rows_fail_validation_on_resume_and_load`, `test_load_rejects_missing_extra_and_mixed_runs`, `test_duplicate_rows_replacing_missing_jobs_are_rejected`, `test_f2_*` | rounds 16–17 |
| A6 U contrasts missing from strata | H and U for all three contrasts per stratum | `test_analyse_requires_both_domains_replication_and_u_strata` | round 16 |
| A7 invented-code check token-based | literal substring exclusion; construction fingerprints unchanged | `test_invented_code_rejects_literal_embedded_occurrence`, `test_design_counts_determinism_and_unchanged_construction` | round 16 |
| A8 multi-domain cache aliasing | `Runner` is single-domain | `test_runner_is_single_domain` | round 16 |

## Operating conditions at launch
* Dedicated server: an idle interactive UI server (`app.py`, started 2026-11-25) was stopped before generation so
  that no other client could reach the inference server.
* Live environment re-checked immediately before design building: server 0.40.16, model digest `0edcdef3…`, Q4_K_M,
  chat-template hash matching both collection manifests.
