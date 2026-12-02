"""Run the pre-registered validation of the exploratory H2 hierarchical model.

  python3 validate_h2.py [--kernel v1|v2] [--workers 10] [--reps 100] [--sbc-reps 200]
Writes results/exploratory_h2/validation.json (v1) or validation_v2.json (v2); never overwrites an existing file.
"""
import argparse
import os
import time

from regime_lab.evaluation.dynamic_validation import run
from regime_lab.util import exclusive_write_json

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--sbc-reps", type=int, default=200)
    ap.add_argument("--kernel", default="v1", choices=("v1", "v2", "v3"))
    a = ap.parse_args()
    reduced = (a.reps, a.sbc_reps) != (100, 200)            # non-registered sizes never take a canonical name
    stem = "validation" if a.kernel == "v1" else f"validation_{a.kernel}"
    dest = f"results/exploratory_h2/{stem}" + (f"_reduced_r{a.reps}_s{a.sbc_reps}" if reduced else "") + ".json"
    if os.path.exists(dest):
        raise SystemExit(f"refusing to overwrite {dest}")
    t = time.time()
    R = run(workers=a.workers, reps=a.reps, sbc_reps=a.sbc_reps, kernel=a.kernel)
    R["config"] = {"reps": a.reps, "sbc_reps": a.sbc_reps, "registered_size": not reduced}
    exclusive_write_json(dest, R)
    for k, v in R["scenarios"].items():
        verdict = (("PASS" if v.get("pass") else "FAIL") + f" (operating criteria {'pass' if v.get('operating_criteria_pass') else 'fail'}, "
                   f"complete {v.get('complete')}, all gates {v.get('all_fits_pass_gate')})") if "pass" in v else ""
        if "coverage" not in v:
            print(f"{k:32s} ALL {v['failed']} FITS FAILED  {verdict}"); continue
        print(f"{k:32s} cov {v['coverage']:.2f}  bias {v['bias']:+.3f} (mcse {v['mcse']:.3f})  "
              f"false/wrong excl {v['wrong_or_false_exclusion_rate']:.2f}  width {v['mean_width']:.2f}  "
              f"rhat-ok {v['frac_rhat_le_1.01']:.2f}  gate-ok {v.get('frac_conv_gate', float('nan')):.2f}  HH {v['mean_HH']:.1f}  fail {v['failed']}  {verdict}")
    if "validation_pass" in R:
        print("FULL VALIDATION:", "PASS" if R["validation_pass"] else "FAIL")
    print("SBC:", {k: (v["hist10"], round(v["chi2_p"], 3)) for k, v in R["sbc"].items()})
    print(f"minutes: {(time.time() - t) / 60:.1f}")
