"""Read-only, independent audit of saved exploratory H2 validation evidence.

    python3 audit_h2.py
    python3 audit_h2.py --validation results/exploratory_h2/validation.json
    python3 audit_h2.py --protocol v3 --out results/exploratory_h2/<new file>.json

Stdlib only: never imports samplers, fits a model, or grants real-data authorization.
JSON goes to stdout, or to an explicitly selected NEW --out file. Exit 0 means
the audit was delivered, not that validation passed. Missing evidence is PENDING.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys


# Independently transcribed from the two locked protocols, not imported from the runner.
SCENARIOS = {"i_difficulty_only": 0., "ii_position_only": 0., "iii_true_dependence": 1.,
             "iv_both_nuisances": 0., "v_negative": -.7, "vi_tau_zero": 0.}
DOMAINS = ("registry", "clinical")
GATED = tuple(SCENARIOS)[:4]
PANELS = ("tau0_gamma0", "tau0.3_gamma0", "tau1_gamma1", "tau1.5_gamma0")
GIG_SETTINGS = ("sum_a2=0.5,N=40", "sum_a2=40.0,N=40", "sum_a2=300.0,N=499")
PARAMETERS = ("gamma", "tau", "ape_existing")
ROOT = Path(__file__).resolve().parent
SOURCE_PATHS = ("audit_h2.py", "regime_lab/evaluation/dynamic_logit.py",
                "regime_lab/evaluation/dynamic_validation.py", "regime_lab/evaluation/dynamic_reference.py",
                "regime_lab/models/diagnostics.py", "regime_lab/models/polyagamma.py",
                "validate_h2.py", "kernel_checks_h2.py",
                "reviews/consult/maintainer-response-and-prereg.md", "results/exploratory_h2/PREREG_v2.md")
ESTIMANDS = ("alpha", "gamma", "tau", "ape_existing", "ape_population")
# Per-protocol constants, transcribed from PREREG_v2.md and PREREG_v3.1.md (not imported from the runner).
# v2 verdict = the three operating criteria; v3 verdict = complete + every fit passes the gate + operating criteria.
PROTOCOLS = {
    "v2": {"kernel": "v2", "schedule": [4, 1000, 1000], "gate_pop_reps": None, "sbc_schedule": None,
           "kernel_keys": ("v1", "v2"), "gated_kernel": "v2", "full_verdict": False,
           "prereg": "results/exploratory_h2/PREREG_v2.md", "prereg_sha": None,
           "validation": "results/exploratory_h2/validation_v2.json",
           "kernel_checks": "results/exploratory_h2/v2_kernel_checks.json"},
    "v3": {"kernel": "v3", "schedule": [4, 1000, 8000], "gate_pop_reps": 20, "sbc_schedule": [1000, 3960, 40],
           "kernel_keys": ("v3",), "gated_kernel": "v3", "full_verdict": True,
           "prereg": "results/exploratory_h2/PREREG_v3.1.md",
           "prereg_sha": "results/exploratory_h2/PREREG_v3.1.sha256",
           "validation": "results/exploratory_h2/validation_v3.json",
           "kernel_checks": "results/exploratory_h2/v3_kernel_checks.json"},
}


def finite(x):
    if type(x) not in (int, float):
        return False
    try:
        return math.isfinite(x)
    except OverflowError:  # a JSON integer too large for a float is not usable numeric evidence
        return False


def mapping(x):
    return x if isinstance(x, dict) else {}


def _gate_from_diagnostics(row):
    """Recompute the five-estimand per-fit gate; absent or non-finite diagnostics fail it (PREREG_v3.1)."""
    diag = row.get("diagnostics")
    if not isinstance(diag, dict):
        return False
    result = True
    for name in ESTIMANDS:
        d = mapping(diag.get(name))
        if not (finite(d.get("rhat")) and finite(d.get("ess_bulk"))):
            result = False
            continue
        if d["rhat"] <= 0 or d["ess_bulk"] < 0:
            return "invalid"  # impossible values (R-hat is a positive square root; ESS is non-negative)
        if d["rhat"] > 1.01 or d["ess_bulk"] < 400:
            result = False
    return result


def _convergence_v3(rows, eligible):
    eligible_ids = {id(r) for r in eligible}
    passed = failed = excluded = 0
    contradictions, failed_ids, invalid_ids = [], [], []
    for row in rows:
        if id(row) not in eligible_ids:
            excluded += 1
            continue
        ok = _gate_from_diagnostics(row)
        if ok == "invalid":
            invalid_ids.append(row.get("rep"))
            failed += 1
            continue
        passed += ok
        failed += not ok
        if not ok:
            failed_ids.append(row.get("rep"))
        if row.get("conv_gate") is not ok:
            contradictions.append(row.get("rep"))
    return {"recomputed_passed": passed, "recomputed_failed": failed, "recomputed_failed_ids": failed_ids,
            "invalid_diagnostic_ids": invalid_ids,
            "rows_excluded_from_gate_tally": excluded, "contradictory_pass_ids": contradictions,
            "gate_decisions_recomputed_from_saved_diagnostics": True,
            "diagnostics_recomputed_from_draws": False,
            "note": "Gate recomputed from saved per-estimand diagnostics (R-hat <= 1.01 and bulk ESS >= 400 for "
                    "alpha, gamma, tau and both APEs); absent or non-finite values fail. Impossible values "
                    "(R-hat <= 0, ESS < 0) are invalid evidence, not a gate result. Recorded flags are "
                    "compared, not trusted."}


def _convergence(rows, eligible):
    passed, failed, unknown, excluded, contradictions = 0, 0, 0, 0, []
    eligible_ids = {id(r) for r in eligible}
    # Saved validation rows expose only gamma/tau diagnostics; alpha/APEs cannot be reconstructed.
    fields = {"rhat": lambda x: x <= 1.01, "rhat_tau": lambda x: x <= 1.01,
              "ess_gamma": lambda x: x >= 400, "ess_tau": lambda x: x >= 400}
    tallies = {k: dict(within_bound=0, outside_bound=0, undefined=0, absent=0) for k in fields}
    for row in rows:
        flag = row.get("conv_gate")
        if id(row) not in eligible_ids:
            excluded += 1
            unknown += 1
        else:
            passed += flag is True
            failed += flag is False
            unknown += type(flag) is not bool
        for key, check in fields.items():
            state = "absent" if key not in row else "undefined" if not finite(row[key]) else \
                    "within_bound" if check(row[key]) else "outside_bound"
            tallies[key][state] += 1
        if flag is True and any(k in row and (not finite(row[k]) or not check(row[k]))
                                for k, check in fields.items()):
            contradictions.append(row.get("rep"))
    return {"recorded_passed": passed, "recorded_failed": failed, "unknown": unknown,
            "rows_excluded_from_gate_tally": excluded, "diagnostics_recomputed": tallies,
            "contradictory_pass_ids": contradictions,
            "all_five_diagnostics_independently_verified": False,
            "aggregate_acceptance_threshold": None,
            "note": "Recorded per-fit flags and independently checked available diagnostics; "
                    "counts use protocol per-fit bounds, with no new replicate-fraction threshold. "
                    "Undefined diagnostics cannot establish convergence. Alpha and APE diagnostics "
                    "are not retained per row, so the five-estimand gate cannot be verified."}


def _cell(rows, truth, gated, stored, protocol="v2"):
    full = PROTOCOLS[protocol]["full_verdict"]
    issues, valid, failures, invalid_numeric = [], [], 0, False
    ids = [r.get("rep") for r in rows]
    ids_valid = all(type(i) is int and 0 <= i < 100 for i in ids)
    counts = Counter(i for i in ids if type(i) is int)
    complete = ids_valid and len(rows) == 100 and set(counts) == set(range(100)) and max(counts.values()) == 1
    if not complete:
        issues.append("replicate_ids_must_be_unique_0_through_99")
    for row in rows:
        if "failed" in row:
            failures += 1
            continue
        if not all(finite(row.get(k)) for k in ("true", "mean", "lo", "hi")):
            issues.append(f"row_{row.get('rep')}_invalid_numeric_evidence")
            invalid_numeric = True
            continue
        if row["true"] != truth or row["lo"] > row["hi"]:
            issues.append(f"row_{row.get('rep')}_truth_or_interval_invalid")
            invalid_numeric = True
            continue
        booleans = {"cover": row["lo"] <= truth <= row["hi"],
                    "excl0_pos": row["lo"] > 0, "excl0_neg": row["hi"] < 0}
        for key, value in booleans.items():
            if key in row and row[key] is not value:
                issues.append(f"row_{row.get('rep')}_{key}_disagrees")
        valid.append(row)
    metrics, criteria = None, None
    if len(valid) >= 2:
        means = [r["mean"] for r in valid]
        metrics = {"coverage": sum(r["lo"] <= truth <= r["hi"] for r in valid) / len(valid),
                   "bias": statistics.mean(means) - truth,
                   "mcse": statistics.stdev(means) / math.sqrt(len(means)),
                   "wrong_or_false_exclusion_rate": sum((r["lo"] > 0 and truth <= 0) or
                                                        (r["hi"] < 0 and truth >= 0) for r in valid) / len(valid)}
        criteria = {"coverage": metrics["coverage"] >= .90,
                    "bias": abs(metrics["bias"]) < 2 * metrics["mcse"],
                    "wrong_or_false_exclusion": metrics["wrong_or_false_exclusion_rate"] <= .05}
    for key, value in {"reps": len(rows), "failed": failures, **(metrics or {})}.items():
        if key in stored and (not finite(stored[key]) or not math.isclose(stored[key], value, rel_tol=1e-10, abs_tol=1e-12)):
            issues.append(f"stored_{key}_disagrees")
    usable = complete and failures == 0 and len(valid) == 100
    convergence = _convergence_v3(rows, valid) if full else _convergence(rows, valid)
    gate_ok = (not full) or convergence["recomputed_failed"] == 0
    if full:
        if convergence["invalid_diagnostic_ids"]:
            issues.append(f"invalid_diagnostic_evidence_reps_{convergence['invalid_diagnostic_ids']}")
        if convergence["contradictory_pass_ids"]:
            issues.append(f"gate_flag_disagrees_or_malformed_reps_{convergence['contradictory_pass_ids']}")
        op_ok = bool(criteria) and all(criteria.values())
        recomputed = {"complete": usable, "all_fits_pass_gate": bool(valid) and gate_ok and len(valid) == len(rows) - failures,
                      "operating_criteria_pass": op_ok}
        for key, value in recomputed.items():
            if gated and key in stored and stored[key] is not value:
                issues.append(f"stored_{key}_disagrees")
        if "frac_conv_gate" in stored:
            frac = convergence["recomputed_passed"] / len(valid) if valid else None
            if frac is None or not finite(stored["frac_conv_gate"]) or not math.isclose(stored["frac_conv_gate"], frac,
                                                                                        rel_tol=1e-10, abs_tol=1e-12):
                issues.append("stored_frac_conv_gate_disagrees")
    if not gated:
        numeric = "NOT_GATED"
    elif not usable:
        numeric = "FAILED" if full and failures else "INVALID" if invalid_numeric else "PENDING"
    elif not all(criteria.values()):
        numeric = "FAILED"
    elif full and convergence["invalid_diagnostic_ids"]:
        numeric = "INVALID"
    elif not gate_ok:
        numeric = "FAILED"
    else:
        numeric = "PASS"
    if not gated:
        status = "NOT_GATED"
    elif not usable:
        status = ("FAILED" if full and failures else "INVALID" if invalid_numeric else "PENDING")
    elif not all(criteria.values()):
        status = "FAILED"
    elif full and convergence["invalid_diagnostic_ids"]:
        status = "INVALID"
    elif not gate_ok:
        status = "FAILED"
    elif issues:
        status = "INVALID"
    else:
        status = "PASS"
    if gated and "pass" in stored:
        if full:
            expected = bool(usable and all(criteria.values()) and gate_ok)
        else:
            expected = all(criteria.values()) if usable else None
        if stored["pass"] is not expected:
            issues.append("stored_pass_disagrees")
            if status == "PASS":
                status = "INVALID"
    return {"status": status, "numeric_status": numeric, "consistency": "INVALID" if issues else "CONSISTENT",
            "complete": usable, "reps_observed": len(rows), "failed": failures,
            "valid_rows": len(valid), "missing_ids": sorted(set(range(100)) - set(counts)),
            "duplicate_ids": sorted(k for k, n in counts.items() if n > 1), "metrics": metrics,
            "criteria": criteria if gated else None, "every_fit_passes_gate": gate_ok if full else None,
            "issues": issues, "convergence": convergence}


def _match(recorded, expected):
    return "UNKNOWN" if recorded is None else "MATCH" if recorded == expected else "DEVIATION"


def audit_validation(data, protocol="v2", prereg_status=None):
    spec = PROTOCOLS[protocol]
    data = mapping(data)
    rows = data.get("sims", [])
    if not isinstance(rows, list):
        return {"status": "INVALID", "issues": ["sims_is_not_a_list"],
                "real_data_authorized": False, "real_data_readiness": "UNKNOWN"}
    grouped = {(d, s): [] for d in DOMAINS for s in SCENARIOS}
    issues = []
    if "scenarios" in data and not isinstance(data["scenarios"], dict):
        issues.append("scenarios_is_not_an_object")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("dom"), str) or not isinstance(row.get("scenario"), str):
            issues.append("malformed_row")
        elif (row["dom"], row["scenario"]) not in grouped:
            issues.append("unexpected_domain_or_scenario")
        else:
            grouped[row["dom"], row["scenario"]].append(row)
    stored = mapping(data.get("scenarios"))
    cells = {f"{d}/{s}": _cell(r, SCENARIOS[s], d == "registry" and s in GATED,
                               mapping(stored.get(f"{d}/{s}")), protocol) for (d, s), r in grouped.items()}
    states = [cells[f"registry/{s}"]["status"] for s in GATED]
    status = "FAILED" if "FAILED" in states else "INVALID" if issues or "INVALID" in states else "PENDING"
    if all(s == "PASS" for s in states) and not issues:
        status = "RECORDED_CRITERIA_PASS"
    nstates = [cells[f"registry/{s}"]["numeric_status"] for s in GATED]
    numeric_status = ("FAILED" if "FAILED" in nstates else "INVALID" if "INVALID" in nstates else
                      "RECORDED_CRITERIA_PASS" if all(s == "PASS" for s in nstates) else "PENDING")
    schedule = data.get("schedule")
    metadata = {"protocol": protocol, "kernel": data.get("kernel"), "schedule": schedule,
                "schedule_status": _match(schedule, spec["schedule"]),
                "note": "Absent metadata is unknown; filename is not evidence of a schedule or kernel."}
    if spec["full_verdict"]:
        metadata.update(kernel_status=_match(data.get("kernel"), spec["kernel"]),
                        gate_pop_reps=data.get("gate_pop_reps"),
                        gate_pop_reps_status=_match(data.get("gate_pop_reps"), spec["gate_pop_reps"]),
                        sbc_schedule=data.get("sbc_schedule"),
                        sbc_schedule_status=_match(data.get("sbc_schedule"), spec["sbc_schedule"]),
                        prereg_sha256_check=prereg_status or "UNKNOWN")
        checks = [metadata[k] for k in ("kernel_status", "schedule_status", "gate_pop_reps_status",
                                        "sbc_schedule_status")] + [{"MATCH": "MATCH", "MISMATCH": "DEVIATION"}
                                                                   .get(prereg_status, "UNKNOWN")]
        conformance = ("DEVIATION" if "DEVIATION" in checks else "UNKNOWN" if "UNKNOWN" in checks else "CONFORMS")
        # A numerical failure stands regardless of conformance; a pass needs conformance and consistency.
        if status == "RECORDED_CRITERIA_PASS" and conformance != "CONFORMS":
            status = "INVALID" if conformance == "DEVIATION" else "PENDING"
        limitations = ["Cell PASS requires 100 successful unique replicates, every fit passing the recomputed "
                       "five-estimand gate, and the three operating criteria (PREREG_v3.1 full verdict).",
                       "gate_pop_reps is read from the artifact's recorded metadata; the audit cannot re-run the APE.",
                       "SBC pop_reps=1 computes a discarded population APE; existing-dossier ranks are unaffected.",
                       "This audit neither calls nor repairs sampler code; see source_binding for the code version audited."]
    else:
        limitations = ["Scenario PASS concerns only the three locked operating-characteristic criteria.",
                       "Current source uses population APE pop_reps=4 in simulation gates versus 20 in the protocol; "
                       "saved artifacts do not independently bind that setting.",
                       "SBC pop_reps=1 computes a discarded population APE; existing-dossier ranks are unaffected.",
                       "summarize_fit (real-data summary) skipped undefined R-hat until the post-v2 fix "
                       "(DEVIATIONS.md); the simulation gate never did. This audit neither calls nor repairs either "
                       "function; see source_binding for the code version audited."]
    extra = {"numeric_status": numeric_status, "protocol_conformance": conformance} if spec["full_verdict"] else {}
    return {"status": status, **extra, "real_data_authorized": False, "real_data_readiness": "UNKNOWN",
            "metadata": metadata, "cells": cells, "issues": issues, "sbc": audit_sbc(data),
            "limitations": limitations}


def audit_sbc(data):
    requested, failed = data.get("sbc_reps"), data.get("sbc_failed")
    counts_ok = type(requested) is int and type(failed) is int and 0 <= failed <= requested
    complete = counts_ok and requested == 200 and failed == 0
    parameters = {}
    for name in PARAMETERS:
        row = mapping(mapping(data.get("sbc")).get(name))
        hist = row.get("hist10")
        valid = isinstance(hist, list) and len(hist) == 10 and all(type(v) is int and v >= 0 for v in hist)
        total = sum(hist) if valid else None
        matches = valid and counts_ok and total == requested - failed
        complete = complete and matches
        expected = total / 10 if total else None
        parameters[name] = {"histogram_valid": valid, "count_matches": bool(matches), "ranks_represented": total,
                            "chi2_statistic": sum((v - expected) ** 2 / expected for v in hist) if expected else None,
                            "recorded_p_value": row.get("chi2_p"),
                            "p_value_verification": "NOT_INDEPENDENTLY_RECOMPUTED"}
    return {"completeness": "COMPLETE" if complete else "INCOMPLETE", "requested": requested, "failed": failed,
            "parameters": parameters, "gate_role": "DIAGNOSTIC_ONLY",
            "limitations": ["Only histograms are saved; individual ranks and their independence cannot be verified.",
                            "Uniformity does not prove convergence or fixed-truth bias control.",
                            "The v2 kernel-check heading says must pass before full validation, but the original "
                            "SBC specification is diagnostic-only with no cutoff. No cutoff is invented here."]}


Z_TOL = 1e-6


SUMMARY_KEYS = ("gibbs_mean", "ref_mean", "gibbs_sd", "ref_sd", "gibbs_ess", "ref_ess")


def _z_recompute(row):
    """Returns None (genuinely z-only: no summary field supplied), "partial" (some missing), "invalid"
    (a supplied value is non-finite, a negative SD, a non-positive ESS, or the arithmetic is non-finite),
    or the recomputed (z_mean, z_sd). Every supplied field is validated before anything else."""
    supplied = [k for k in SUMMARY_KEYS if k in row]
    if not supplied:
        return None
    for k in supplied:
        v = row[k]
        if not finite(v) or (k.endswith("_sd") and v < 0) or (k.endswith("_ess") and v <= 0):
            return "invalid"
    if len(supplied) < len(SUMMARY_KEYS):
        return "partial"
    gm, rm, gs, rs, ge, re = (row[k] for k in SUMMARY_KEYS)
    try:
        den_m = math.sqrt(gs ** 2 / ge + rs ** 2 / re)
        den_s = math.sqrt(gs ** 2 / (2 * ge) + rs ** 2 / (2 * re))
        if not (finite(den_m) and finite(den_s)) or den_m <= 0 or den_s <= 0:
            return "invalid"
        z = ((gm - rm) / den_m, (gs - rs) / den_s)
    except (OverflowError, ZeroDivisionError, ValueError):
        return "invalid"
    return z if all(finite(v) for v in z) else "invalid"


def audit_kernel_checks(data, protocol="v2"):
    spec = PROTOCOLS[protocol]
    full = spec["full_verdict"]
    data = mapping(data)
    arithmetic = []
    gig, kernels, issues = {}, {}, []
    if set(mapping(data.get("gig"))) - set(GIG_SETTINGS):
        issues.append("unexpected_gig_setting")
    if set(mapping(data.get("reference"))) - set(PANELS):
        issues.append("unexpected_reference_panel")
    reference_metadata = {name: {"recorded_acceptance": mapping(mapping(data.get("reference")).get(name)).get("accept_ref"),
                                 "mixing_verified": False} for name in PANELS}
    for name in GIG_SETTINGS:
        row = mapping(mapping(data.get("gig")).get(name))
        p = row.get("ks_p")
        status = "PENDING" if not finite(p) or not 0 <= p <= 1 else "PASS" if p > .01 else "FAILED"
        gig[name] = {"ks_p": p, "status": status}
        if "pass" in row and row["pass"] is not (status == "PASS"):
            issues.append(f"gig/{name}/stored_pass_disagrees")
    for kernel in spec["kernel_keys"]:
        checks, zs = {}, []
        for panel in PANELS:
            params = mapping(mapping(mapping(data.get("reference")).get(panel)).get(kernel))
            for par in ("alpha", "gamma", "tau"):
                row = mapping(params.get(par))
                z = [row.get("z_mean"), row.get("z_sd")]
                valid = all(finite(v) for v in z)
                if full and row:
                    recomputed = _z_recompute(row)
                    if recomputed is None:
                        arithmetic.append("z_only")
                    elif recomputed == "partial":
                        arithmetic.append("partial")
                        issues.append(f"{kernel}/{panel}/{par}/partial_summary_inputs")
                        valid = False
                    elif recomputed == "invalid":
                        arithmetic.append("invalid")
                        issues.append(f"{kernel}/{panel}/{par}/invalid_summary_inputs")
                        valid = False
                    else:
                        arithmetic.append("ok")
                        for name, stored_z, new_z in (("z_mean", z[0], recomputed[0]), ("z_sd", z[1], recomputed[1])):
                            if not finite(stored_z) or not math.isclose(stored_z, new_z, rel_tol=Z_TOL, abs_tol=Z_TOL):
                                issues.append(f"{kernel}/{panel}/{par}/{name}_stale")
                        z = list(recomputed)  # threshold the recomputed statistics, not the stored ones
                        valid = True
                status = "PENDING" if not valid else "PASS" if all(abs(v) < 4 for v in z) else "FAILED"
                checks[f"{panel}/{par}"] = status
                if valid:
                    zs.extend(abs(v) for v in z)
                if "pass" in row and row["pass"] is not (status == "PASS"):
                    issues.append(f"{kernel}/{panel}/{par}/stored_pass_disagrees")
        status = "FAILED" if "FAILED" in checks.values() else "PENDING" if "PENDING" in checks.values() else "PASS"
        kernels[kernel] = {"status": status, "checks": checks, "max_abs_z": max(zs) if zs else None,
                           "gate_role": ("NOT_GATED" if kernel != spec["gated_kernel"]
                                         else f"{kernel.upper()}_REFERENCE_CHECK")}
    gated = spec["gated_kernel"]
    states = [r["status"] for r in gig.values()] + [kernels[gated]["status"]]
    status = "FAILED" if "FAILED" in states else "PENDING" if "PENDING" in states else "PASS"
    for key, expected in (("pass_gig", all(r["status"] == "PASS" for r in gig.values())),
                          (f"pass_reference_{gated}", kernels[gated]["status"] == "PASS")):
        if key in data and data[key] is not expected:
            issues.append(f"{key}/stored_flag_disagrees")
    extra = {}
    if full:
        if data.get("kernel") != spec["kernel"]:
            issues.append(f"kernel_identity_{'absent' if data.get('kernel') is None else 'mismatch'}")
        extra["z_arithmetic"] = ("VERIFIED" if arithmetic and all(a == "ok" for a in arithmetic) else
                                 "NOT_VERIFIABLE_Z_ONLY" if arithmetic and all(a == "z_only" for a in arithmetic) else
                                 "PARTIAL_OR_INVALID" if arithmetic else "NO_EVIDENCE")
        # Numeric failure stands; otherwise invalid inputs or inconsistencies block PASS, and partial
        # summaries leave the check PENDING (never a silent downgrade to the z-only scope).
        if status != "FAILED":
            if any("invalid_summary_inputs" in i for i in issues):
                status = "INVALID"
            elif "partial" in arithmetic and status == "PENDING":
                pass
            elif "partial" in arithmetic:
                status = "PENDING"
            elif issues and status == "PASS":
                status = "INVALID"
    return {"status": status, **extra, "gig": gig, "kernels": kernels, "issues": issues,
            "reference_metadata": reference_metadata,
            "scope": "GIG and small-panel reference checks only; not full validation or SBC.",
            "limitations": ["Finite quadrature is approximate; quadrature-order sensitivity is not recorded.",
                            "The reference is one segmented trajectory, not four independent chains.",
                            "Agreement does not isolate the cause of full-design bias."]}


def _label(path):
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return path.name  # Keep local absolute paths out of portable reports.


def _load(path):
    path = Path(path)
    provenance = {"path": _label(path), "sha256": None}
    try:
        raw = path.read_bytes()
        provenance["sha256"] = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("object required")
        return data, {**provenance, "status": "AVAILABLE"}
    except FileNotFoundError:
        return None, {**provenance, "status": "PENDING", "reason": "file_absent"}
    except (OSError, ValueError, UnicodeError):
        return None, {**provenance, "status": "INVALID", "reason": "unreadable_or_invalid_json_object"}


def _json_safe(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _prereg_check(spec):
    if spec["prereg_sha"] is None:
        return "NOT_LOCKED_BY_HASH"
    try:
        recorded = (ROOT / spec["prereg_sha"]).read_text().split()[0]
        actual = hashlib.sha256((ROOT / spec["prereg"]).read_bytes()).hexdigest()
    except (OSError, IndexError):
        return "UNAVAILABLE"
    return "MATCH" if recorded == actual else "MISMATCH"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", choices=sorted(PROTOCOLS), default="v2",
                        help="Pre-registration the evidence is audited against (default v2, the original audit)")
    parser.add_argument("--validation", default=None)
    parser.add_argument("--kernel-checks", default=None)
    parser.add_argument("--out", help="Optional new JSON file; existing files are refused")
    args = parser.parse_args(argv)
    spec = PROTOCOLS[args.protocol]
    report = {"audit_version": 2, "exploratory": True, "synthetic": True,
              "real_data_authorized": False, "real_data_readiness": "UNKNOWN",
              "protocol": {"name": args.protocol, "prereg": spec["prereg"],
                           "prereg_sha256_check": _prereg_check(spec)},
              "artifacts": {}, "sources": {}}
    for key, path, audit in (("validation", args.validation or str(ROOT / spec["validation"]), audit_validation),
                             ("kernel_checks", args.kernel_checks or str(ROOT / spec["kernel_checks"]),
                              audit_kernel_checks)):
        data, provenance = _load(path)
        report["artifacts"][key] = provenance
        if data is None:
            report[key] = {"status": provenance["status"]}
        elif key == "validation":
            report[key] = audit_validation(data, args.protocol,
                                           prereg_status=report["protocol"]["prereg_sha256_check"])
        else:
            report[key] = audit(data, args.protocol)
    for name in dict.fromkeys(SOURCE_PATHS + (spec["prereg"],)):
        path = ROOT / name
        try:
            report["sources"][name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "status": "AVAILABLE"}
        except OSError:
            report["sources"][name] = {"sha256": None, "status": "UNAVAILABLE"}
    report["source_binding"] = "Hashes describe files at audit time, not proven versions used by historical fits."
    if spec["full_verdict"]:
        v, k = report["validation"].get("status"), report["kernel_checks"].get("status")
        overall = ("FAILED" if "FAILED" in (v, k) else
                   "PASS" if v == "RECORDED_CRITERIA_PASS" and k == "PASS" else
                   "INVALID" if "INVALID" in (v, k) else "PENDING")
        report["overall"] = {"status": overall, "validation": v, "kernel_checks": k,
                             "note": "PASS needs numeric criteria, protocol conformance (metadata and prereg hash), "
                                     "consistent stored flags and passing kernel checks. A matching hash file shows "
                                     "local consistency, not the historical locking time. Never authorises real data."}
    text = json.dumps(_json_safe(report), indent=2, allow_nan=False) + "\n"
    if args.out:
        try:
            with open(args.out, "x", encoding="utf-8") as stream:
                stream.write(text)
        except OSError as exc:
            print(f"Audit output refused: {type(exc).__name__}", file=sys.stderr)
            return 2
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
