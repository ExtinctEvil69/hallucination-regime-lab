# H2 v3 validation: run record

* Pre-registration: `PREREG_v3.1.md`, sha256 `43257efdeceb1b6f53745f4d8508d857e740a71c4a6cbf2d123c121dd65a90b2` (supersedes `PREREG_v3.md`, kept).
* Launched: 2026-11-26 02:30 MST. Command: `python3 validate_h2.py --kernel v3 --workers 10`, run once. Output:
  `validation_v3.json` (exclusive creation). Code hashes at launch:
  * `regime_lab/evaluation/dynamic_logit.py`: `bd12e2df239789bcfe1a0f3cb91fe7e355f29e97596f8f0963873a00870c9938`
  * `regime_lab/evaluation/dynamic_validation.py`: `778aa4ace909f47bdd68474c90f1f3731d926ad81cbf92b709c7554203c2f1b6`
  * `regime_lab/models/polyagamma.py`: `ece203779855d9bc374cadadf7f52501e04615801137ff689c190b327f005db2`
  * `validate_h2.py`: `492261e05bfc2d48a15fb470511e64d7fe2a2cf103131a5bc3ca5b94d1a106a7`

## Disclosure: smoke run before launch
After v3.1 was frozen, and before this launch, a one-replicate end-to-end smoke run was executed and not saved:
`run(workers=10, reps=1, sbc_reps=4, kernel="v3")`. It ran without a crash. The rep-0 fits of registry i–iv all
passed the per-fit gate (τ bulk ESS 3624 / 2660 / 1198 / 3411), and 4/4 SBC replicates completed. One clinical rep-0 fit
failed (counted). Rep 0 of this full run uses the same seeds and reproduces those fits; it is not omitted or replaced.
Nothing (code, thresholds, schedule, launch decision) was changed in response to those values. The only change after
the smoke run was the review-9 failure-handling fix (setup and simulation moved inside the counted-failure `try`),
which cannot change any successful fit.
