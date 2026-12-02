"""Adversarial artifact checks; no simulation, network, or fitted real-data model."""
import json

import pytest

from audit_h2 import audit_validation, audit_kernel_checks, audit_sbc, main


SCENARIOS = {"i_difficulty_only": 0., "ii_position_only": 0., "iii_true_dependence": 1.,
             "iv_both_nuisances": 0., "v_negative": -.7, "vi_tau_zero": 0.}


@pytest.fixture
def artifact():
    rows = []
    for dom in ("registry", "clinical"):
        for scenario, truth in SCENARIOS.items():
            for rep in range(100):
                rows.append({"dom": dom, "scenario": scenario, "rep": rep, "true": truth,
                             "mean": truth + (.1 if rep % 2 else -.1), "lo": truth - .5, "hi": truth + .5,
                             "cover": True, "excl0_pos": truth > .5, "excl0_neg": truth < -.5,
                             "conv_gate": False, "rhat": 1.2, "rhat_tau": 1.3,
                             "ess_gamma": 80., "ess_tau": 60.})
    return {"kernel": "v2", "schedule": [4, 1000, 1000], "sims": rows,
            "scenarios": {}, "sbc_reps": 200, "sbc_failed": 0,
            "sbc": {k: {"hist10": [20] * 10, "chi2_p": 1.}
                    for k in ("gamma", "tau", "ape_existing")}}


def cell(result, name="registry/i_difficulty_only"):
    return result["cells"][name]


def test_recompute_not_stored_pass_and_no_new_convergence_threshold(artifact):
    result = audit_validation(artifact)
    assert cell(result)["status"] == "PASS"
    assert cell(result)["convergence"]["recorded_failed"] == 100
    assert result["cells"]["clinical/i_difficulty_only"]["status"] == "NOT_GATED"
    assert result["real_data_authorized"] is False
    assert result["real_data_readiness"] == "UNKNOWN"
    for row in artifact["sims"][:100]:
        row["mean"] += 2
    artifact["scenarios"]["registry/i_difficulty_only"] = {"pass": True}
    result = audit_validation(artifact)
    assert cell(result)["status"] == "FAILED"
    assert "stored_pass_disagrees" in cell(result)["issues"]


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "failed", "nan", "wrong_truth", "bad_interval"])
def test_bad_replicates_never_pass(artifact, mutation):
    if mutation == "missing":
        artifact["sims"].pop(0)
    elif mutation == "duplicate":
        artifact["sims"][0]["rep"] = 1
    elif mutation == "failed":
        artifact["sims"][0] = {"dom": "registry", "scenario": "i_difficulty_only", "rep": 0, "failed": "rank"}
    elif mutation == "nan":
        artifact["sims"][0]["mean"] = float("nan")
    elif mutation == "wrong_truth":
        artifact["sims"][0]["true"] = 1.
    else:
        artifact["sims"][0].update(lo=2., hi=-2.)
    assert cell(audit_validation(artifact))["status"] in ("PENDING", "INVALID")


def test_stored_boolean_lie_detected_and_nan_convergence_flagged(artifact):
    artifact["sims"][0].update(cover=False, conv_gate=True, rhat=float("nan"))
    result = cell(audit_validation(artifact))
    assert result["status"] == "INVALID"
    assert "row_0_cover_disagrees" in result["issues"]
    assert result["convergence"]["contradictory_pass_ids"] == [0]


def test_convergence_audits_available_numbers_without_recorded_gate(artifact):
    for row in artifact["sims"]:
        del row["conv_gate"]
    conv = cell(audit_validation(artifact))["convergence"]
    assert conv["diagnostics_recomputed"]["rhat"]["outside_bound"] == 100
    assert conv["unknown"] == 100
    artifact["sims"][0]["failed"] = "failure"
    artifact["sims"][1]["mean"] = float("nan")
    artifact["sims"][2]["rhat"] = float("nan")
    del artifact["sims"][3]["rhat"]
    conv = cell(audit_validation(artifact))["convergence"]
    assert conv["rows_excluded_from_gate_tally"] == 2
    assert conv["recorded_passed"] + conv["recorded_failed"] + conv["unknown"] == 100
    assert conv["diagnostics_recomputed"]["rhat"] == {
        "within_bound": 0, "outside_bound": 98, "undefined": 1, "absent": 1}


def test_unknown_schedule_is_not_inferred_and_short_schedule_is_deviation(artifact):
    del artifact["kernel"]
    del artifact["schedule"]
    result = audit_validation(artifact)
    assert result["metadata"]["kernel"] is None
    assert result["metadata"]["schedule_status"] == "UNKNOWN"
    artifact.update(kernel="v2", schedule=[2, 500, 500])
    assert audit_validation(artifact)["metadata"]["schedule_status"] == "DEVIATION"


def test_empty_all_failed_and_invalid_artifacts_are_reported(artifact):
    assert cell(audit_validation({}))["status"] == "PENDING"
    artifact["sims"] = [dict(r, failed="synthetic failure") for r in artifact["sims"]]
    assert cell(audit_validation(artifact))["status"] == "PENDING"
    assert cell(audit_validation(artifact))["metrics"] is None


def test_sbc_histogram_does_not_authorize_or_hide_missing_replicates(artifact):
    good = audit_sbc(artifact)
    assert good["completeness"] == "COMPLETE"
    assert good["parameters"]["gamma"]["chi2_statistic"] == 0.
    assert good["parameters"]["gamma"]["p_value_verification"] == "NOT_INDEPENDENTLY_RECOMPUTED"
    artifact["sbc"]["tau"]["hist10"][0] -= 1
    assert audit_sbc(artifact)["completeness"] == "INCOMPLETE"
    artifact["sbc_reps"] = 20
    assert audit_sbc(artifact)["completeness"] == "INCOMPLETE"


def test_kernel_flags_cannot_replace_complete_numeric_evidence():
    assert audit_kernel_checks({"pass_gig": True, "pass_reference_v2": True})["status"] == "PENDING"


def test_kernel_numeric_fail_overrides_stored_pass():
    from audit_h2 import GIG_SETTINGS, PANELS
    record = {"gig": {k: {"ks_p": .5, "pass": True} for k in GIG_SETTINGS},
              "reference": {k: {v: {p: {"z_mean": 0., "z_sd": 0., "pass": True}
                                        for p in ("alpha", "gamma", "tau")}
                                  for v in ("v1", "v2")} for k in PANELS},
              "pass_gig": True, "pass_reference_v2": True}
    assert audit_kernel_checks(record)["status"] == "PASS"
    record["reference"][PANELS[0]]["v1"]["tau"]["z_mean"] = -2.7
    assert audit_kernel_checks(record)["kernels"]["v1"]["max_abs_z"] == 2.7
    assert audit_kernel_checks(record)["kernels"]["v1"]["gate_role"] == "NOT_GATED"
    record["reference"][PANELS[0]]["v2"]["tau"]["z_sd"] = 4.
    assert audit_kernel_checks(record)["status"] == "FAILED"


def test_kernel_gig_boundary_extra_panels_and_reference_metadata():
    from audit_h2 import GIG_SETTINGS, PANELS
    record = {"gig": {GIG_SETTINGS[0]: {"ks_p": .01, "pass": True}, "extra": {}},
              "reference": {PANELS[0]: {"accept_ref": 0.}, "unexpected": {}}, "pass_gig": True}
    result = audit_kernel_checks(record)
    assert result["status"] == "FAILED"
    assert "unexpected_gig_setting" in result["issues"]
    assert "unexpected_reference_panel" in result["issues"]
    assert "pass_gig/stored_flag_disagrees" in result["issues"]
    assert result["reference_metadata"][PANELS[0]]["recorded_acceptance"] == 0.


def test_missing_file_pending_exclusive_output_and_no_source_changes(tmp_path, capsys):
    out = tmp_path / "audit.json"
    args = ["--validation", str(tmp_path / "absent.json"), "--kernel-checks", str(tmp_path / "absent-kernel.json")]
    assert main(args + ["--out", str(out)]) == 0
    first = out.read_bytes()
    result = json.loads(first)
    assert result["validation"]["status"] == "PENDING"
    assert result["real_data_authorized"] is False
    assert main(args + ["--out", str(out)]) == 2
    assert out.read_bytes() == first
    assert not (tmp_path / "absent.json").exists()


def test_corrupt_file_invalid_and_json_output_never_nan(tmp_path, capsys):
    source = tmp_path / "bad.json"
    source.write_text('{"sims": NaN}')
    original = source.read_bytes()
    assert main(["--validation", str(source), "--kernel-checks", str(tmp_path / "missing")]) == 0
    output = capsys.readouterr().out
    result = json.loads(output)
    assert result["validation"]["status"] == "INVALID"
    assert "NaN" not in output
    assert source.read_bytes() == original


def test_unknown_cell_and_summary_contradiction_visible(artifact):
    artifact["sims"].append(dict(artifact["sims"][0], dom="unknown"))
    artifact["scenarios"]["registry/i_difficulty_only"] = {"coverage": 0., "reps": 99}
    result = audit_validation(artifact)
    assert result["issues"]
    assert cell(result)["status"] == "INVALID"
    assert "stored_coverage_disagrees" in cell(result)["issues"]


def test_malformed_collections_not_silently_accepted(artifact):
    artifact["scenarios"] = []
    assert "scenarios_is_not_an_object" in audit_validation(artifact)["issues"]
    artifact["sims"] = None
    assert audit_validation(artifact)["status"] == "INVALID"


def test_non_object_input_and_unavailable_output_directory(tmp_path, capsys):
    source = tmp_path / "array.json"
    source.write_text("[]")
    args = ["--validation", str(source), "--kernel-checks", str(tmp_path / "missing")]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["validation"]["status"] == "INVALID"
    assert main(args + ["--out", str(tmp_path / "absent" / "out.json")]) == 2


# ---- v3 protocol (PREREG_v3.1): full verdict, five-estimand gate, v3 metadata ----
ESTIMANDS = ("alpha", "gamma", "tau", "ape_existing", "ape_population")


@pytest.fixture
def artifact_v3(artifact):
    for row in artifact["sims"]:
        row.update(conv_gate=True, rhat=1.0, rhat_tau=1.0, ess_gamma=5000., ess_tau=1500.,
                   diagnostics={e: {"rhat": 1.001, "ess_bulk": 1500., "ess_tail": 1500.} for e in ESTIMANDS})
    artifact.update(kernel="v3", schedule=[4, 1000, 8000], gate_pop_reps=20, sbc_schedule=[1000, 3960, 40])
    return artifact


def test_v3_metadata_matches_only_under_v3_protocol(artifact_v3):
    meta = audit_validation(artifact_v3, protocol="v3")["metadata"]
    assert meta["schedule_status"] == "MATCH"
    assert meta["kernel_status"] == "MATCH"
    assert meta["gate_pop_reps_status"] == "MATCH"
    assert meta["sbc_schedule_status"] == "MATCH"
    assert audit_validation(artifact_v3)["metadata"]["schedule_status"] == "DEVIATION"  # v2 default unchanged
    artifact_v3["gate_pop_reps"] = 4
    assert audit_validation(artifact_v3, protocol="v3")["metadata"]["gate_pop_reps_status"] == "DEVIATION"


def test_v3_cell_passes_only_when_every_fit_passes_recomputed_five_estimand_gate(artifact_v3):
    assert cell(audit_validation(artifact_v3, protocol="v3"))["status"] == "PASS"
    artifact_v3["sims"][0]["diagnostics"]["ape_population"]["ess_bulk"] = 399.  # recorded flag still True
    result = cell(audit_validation(artifact_v3, protocol="v3"))
    assert result["status"] == "FAILED"
    assert result["convergence"]["recomputed_failed"] == 1
    assert result["convergence"]["contradictory_pass_ids"] == [0]
    assert result["convergence"]["gate_decisions_recomputed_from_saved_diagnostics"] is True


@pytest.mark.parametrize("mutation", ["nan_rhat", "missing_estimand", "missing_diagnostics", "rhat_over"])
def test_v3_bad_or_absent_diagnostics_never_pass(artifact_v3, mutation):
    diag = artifact_v3["sims"][0]["diagnostics"]
    if mutation == "nan_rhat":
        diag["tau"]["rhat"] = float("nan")
    elif mutation == "missing_estimand":
        del diag["alpha"]
    elif mutation == "missing_diagnostics":
        del artifact_v3["sims"][0]["diagnostics"]
    else:
        diag["tau"]["rhat"] = 1.0107
    artifact_v3["sims"][0]["conv_gate"] = False
    assert cell(audit_validation(artifact_v3, protocol="v3"))["status"] == "FAILED"


def test_v3_operating_failure_still_fails_and_stored_full_pass_checked(artifact_v3):
    for row in artifact_v3["sims"][:100]:
        row["mean"] += 2
    artifact_v3["scenarios"]["registry/i_difficulty_only"] = {"pass": True}
    result = cell(audit_validation(artifact_v3, protocol="v3"))
    assert result["status"] == "FAILED"
    assert "stored_pass_disagrees" in result["issues"]


def test_v3_kernel_checks_use_v3_reference():
    from audit_h2 import GIG_SETTINGS, PANELS
    record = {"gig": {k: {"ks_p": .5, "pass": True} for k in GIG_SETTINGS},
              "reference": {k: {"v3": {p: {"z_mean": 0., "z_sd": 0., "pass": True}
                                       for p in ("alpha", "gamma", "tau")}} for k in PANELS},
              "pass_gig": True, "pass_reference_v3": True, "kernel": "v3"}
    result = audit_kernel_checks(record, protocol="v3")
    assert result["status"] == "PASS"
    assert set(result["kernels"]) == {"v3"}
    record["reference"][PANELS[1]]["v3"]["gamma"]["z_mean"] = 4.5
    result = audit_kernel_checks(record, protocol="v3")
    assert result["status"] == "FAILED"
    assert "pass_reference_v3/stored_flag_disagrees" in result["issues"]


def test_v3_main_binds_prereg_and_reports_protocol(tmp_path, artifact_v3):
    source = tmp_path / "val.json"
    source.write_text(json.dumps(artifact_v3))
    out = tmp_path / "audit.json"
    assert main(["--protocol", "v3", "--validation", str(source),
                 "--kernel-checks", str(tmp_path / "absent"), "--out", str(out)]) == 0
    result = json.loads(out.read_text())
    assert result["protocol"]["name"] == "v3"
    assert result["protocol"]["prereg"] == "results/exploratory_h2/PREREG_v3.1.md"
    assert result["protocol"]["prereg_sha256_check"] in ("MATCH", "MISMATCH", "UNAVAILABLE")
    assert "results/exploratory_h2/PREREG_v3.1.md" in result["sources"]
    assert result["real_data_authorized"] is False
    assert not any("pop_reps=4" in s for s in result["validation"]["limitations"])


# ---- round-12 review: fail-closed protocol conformance, contradictions, kernel arithmetic ----
def _passing_v3(artifact_v3):
    return audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH")


def test_v3_clean_artifact_passes_only_with_matching_prereg(artifact_v3):
    assert _passing_v3(artifact_v3)["status"] == "RECORDED_CRITERIA_PASS"
    for prereg in ("MISMATCH", "UNAVAILABLE", None):
        result = audit_validation(artifact_v3, protocol="v3", prereg_status=prereg)
        assert result["status"] != "RECORDED_CRITERIA_PASS"
        assert result["protocol_conformance"] != "CONFORMS"


@pytest.mark.parametrize("field,value", [("kernel", "v2"), ("schedule", [1, 1, 1]), ("gate_pop_reps", 4),
                                         ("sbc_schedule", [1, 1, 1]), ("kernel", None), ("gate_pop_reps", None)])
def test_v3_wrong_or_missing_metadata_blocks_pass(artifact_v3, field, value):
    if value is None:
        del artifact_v3[field]
    else:
        artifact_v3[field] = value
    result = audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH")
    assert result["status"] in ("INVALID", "PENDING")
    assert result["protocol_conformance"] in ("DEVIATION", "UNKNOWN")


def test_v3_numeric_failure_preserved_even_when_conformance_unknown(artifact_v3):
    for row in artifact_v3["sims"][:100]:
        row["mean"] += 2
    del artifact_v3["kernel"]
    assert audit_validation(artifact_v3, protocol="v3")["status"] == "FAILED"


@pytest.mark.parametrize("flag", [False, None, "yes"])
def test_v3_gate_flag_contradiction_or_malformed_blocks_pass(artifact_v3, flag):
    if flag is None:
        del artifact_v3["sims"][0]["conv_gate"]
    else:
        artifact_v3["sims"][0]["conv_gate"] = flag
    result = audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH")
    assert cell(result)["consistency"] == "INVALID"
    assert cell(result)["status"] == "INVALID"
    assert result["status"] == "INVALID"


@pytest.mark.parametrize("key,value", [("complete", False), ("all_fits_pass_gate", False),
                                       ("operating_criteria_pass", False), ("frac_conv_gate", 0.5), ("pass", False)])
def test_v3_stored_aggregate_contradiction_visible(artifact_v3, key, value):
    artifact_v3["scenarios"]["registry/i_difficulty_only"] = {key: value}
    result = cell(audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH"))
    assert result["status"] == "INVALID"
    assert any(i.startswith(f"stored_{key}") for i in result["issues"])


@pytest.mark.parametrize("estimand", ESTIMANDS)
@pytest.mark.parametrize("field", ["rhat", "ess_bulk"])
def test_v3_non_finite_diagnostic_fails_each_estimand(artifact_v3, estimand, field):
    artifact_v3["sims"][5]["diagnostics"][estimand][field] = float("inf") if field == "rhat" else float("nan")
    artifact_v3["sims"][5]["conv_gate"] = False
    result = cell(audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH"))
    assert result["status"] == "FAILED"
    assert result["convergence"]["recomputed_failed_ids"] == [5]


def _kernel_record(kernel="v3"):
    from audit_h2 import GIG_SETTINGS, PANELS
    import math
    def par(gm, rm, gs, rs, ge, re):
        return {"gibbs_mean": gm, "ref_mean": rm, "gibbs_sd": gs, "ref_sd": rs, "gibbs_ess": ge, "ref_ess": re,
                "z_mean": (gm - rm) / math.sqrt(gs ** 2 / ge + rs ** 2 / re),
                "z_sd": (gs - rs) / math.sqrt(gs ** 2 / (2 * ge) + rs ** 2 / (2 * re)), "pass": True}
    return {"gig": {k: {"ks_p": .5, "pass": True} for k in GIG_SETTINGS},
            "reference": {k: {kernel: {p: par(.1, .11, .3, .31, 2000., 1500.) for p in ("alpha", "gamma", "tau")}}
                          for k in PANELS},
            "pass_gig": True, f"pass_reference_{kernel}": True, "kernel": kernel}


def test_v3_kernel_z_recomputed_and_stale_z_detected():
    from audit_h2 import PANELS
    record = _kernel_record()
    result = audit_kernel_checks(record, protocol="v3")
    assert result["status"] == "PASS"
    assert result["z_arithmetic"] == "VERIFIED"
    record["reference"][PANELS[2]]["v3"]["tau"]["gibbs_mean"] = 5.0   # stale passing z left in place
    result = audit_kernel_checks(record, protocol="v3")
    assert result["status"] == "FAILED"
    assert any("z_mean_stale" in i for i in result["issues"])


def test_v3_kernel_identity_and_flag_contradictions_block_pass():
    record = _kernel_record()
    record["kernel"] = "v2"
    assert audit_kernel_checks(record, protocol="v3")["status"] == "INVALID"
    record = _kernel_record()
    record["pass_gig"] = False
    assert audit_kernel_checks(record, protocol="v3")["status"] == "INVALID"
    record = _kernel_record()
    del record["reference"]["tau1_gamma1"]
    assert audit_kernel_checks(record, protocol="v3")["status"] == "PENDING"


def test_v3_kernel_z_only_evidence_reports_reduced_scope():
    record = _kernel_record()
    for panel in record["reference"].values():
        for p in panel["v3"].values():
            for k in ("gibbs_mean", "ref_mean", "gibbs_sd", "ref_sd", "gibbs_ess", "ref_ess"):
                del p[k]
    result = audit_kernel_checks(record, protocol="v3")
    assert result["z_arithmetic"] == "NOT_VERIFIABLE_Z_ONLY"


def test_v3_main_overall_requires_kernel_pass(tmp_path, artifact_v3):
    source = tmp_path / "val.json"
    source.write_text(json.dumps(artifact_v3))
    kern = tmp_path / "kern.json"
    record = _kernel_record()
    record["reference"]["tau0_gamma0"]["v3"]["alpha"]["z_mean"] = 9.0
    kern.write_text(json.dumps(record))
    out = tmp_path / "audit.json"
    assert main(["--protocol", "v3", "--validation", str(source), "--kernel-checks", str(kern), "--out", str(out)]) == 0
    result = json.loads(out.read_text())
    assert result["overall"]["status"] != "PASS"
    assert result["real_data_authorized"] is False


# ---- round-13 review: malformed kernel summaries, numeric vs consistency status, label scope ----
def test_v3_negative_sd_cannot_pass():
    from audit_h2 import PANELS
    record = _kernel_record()
    p = record["reference"][PANELS[0]]["v3"]["gamma"]
    p.update(gibbs_sd=-.3, ref_sd=-.3, gibbs_mean=.1, ref_mean=.1, z_mean=0., z_sd=0.)
    result = audit_kernel_checks(record, protocol="v3")
    assert result["status"] == "INVALID"
    assert result["z_arithmetic"] != "VERIFIED"


@pytest.mark.parametrize("mutation", ["invalid_retained", "stale_z"])
def test_v3_partial_summary_cannot_pass(mutation):
    from audit_h2 import PANELS
    record = _kernel_record()
    p = record["reference"][PANELS[1]]["v3"]["alpha"]
    del p["ref_ess"]
    if mutation == "invalid_retained":
        p["gibbs_ess"] = -1.
    else:
        p["gibbs_mean"] = 5.
    result = audit_kernel_checks(record, protocol="v3")
    assert result["status"] in ("PENDING", "INVALID")
    assert result["z_arithmetic"] == "PARTIAL_OR_INVALID"


def test_v3_malformed_kernel_summary_blocks_overall_pass(tmp_path, artifact_v3):
    from audit_h2 import PANELS
    source = tmp_path / "val.json"
    source.write_text(json.dumps(artifact_v3))
    record = _kernel_record()
    record["reference"][PANELS[0]]["v3"]["tau"].update(gibbs_sd=-.3, ref_sd=-.3, gibbs_mean=.1, ref_mean=.1,
                                                         z_mean=0., z_sd=0.)
    kern = tmp_path / "kern.json"
    kern.write_text(json.dumps(record))
    out = tmp_path / "audit.json"
    assert main(["--protocol", "v3", "--validation", str(source), "--kernel-checks", str(kern), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["overall"]["status"] != "PASS"


def test_v3_overflowing_summary_is_typed_non_pass():
    from audit_h2 import PANELS
    record = _kernel_record()
    record["reference"][PANELS[0]]["v3"]["alpha"].update(gibbs_sd=1e308, ref_sd=1e308)
    assert audit_kernel_checks(record, protocol="v3")["status"] in ("INVALID", "FAILED", "PENDING")


def test_v3_numeric_status_ignores_flag_consistency(artifact_v3):
    artifact_v3["sims"][0]["conv_gate"] = False   # diagnostics still pass
    result = audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH")
    assert result["numeric_status"] == "RECORDED_CRITERIA_PASS"
    assert result["status"] == "INVALID"
    assert cell(result)["numeric_status"] == "PASS"


def test_v3_convergence_label_names_gate_decisions_not_diagnostics(artifact_v3):
    conv = cell(audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH"))["convergence"]
    assert conv["gate_decisions_recomputed_from_saved_diagnostics"] is True
    assert conv["diagnostics_recomputed_from_draws"] is False
    assert "all_five_diagnostics_independently_verified" not in conv


# ---- round-14 review: impossible R-hat and integer overflow ----
@pytest.mark.parametrize("rhat", [-1.0, 0.0])
def test_v3_non_positive_rhat_is_invalid_evidence(tmp_path, artifact_v3, rhat):
    artifact_v3["sims"][0]["diagnostics"]["alpha"]["rhat"] = rhat
    result = audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH")
    assert result["status"] != "RECORDED_CRITERIA_PASS"
    assert cell(result)["status"] == "INVALID"
    assert cell(result)["convergence"]["invalid_diagnostic_ids"] == [0]
    source = tmp_path / "val.json"
    source.write_text(json.dumps(artifact_v3))
    kern = tmp_path / "kern.json"
    kern.write_text(json.dumps(_kernel_record()))
    out = tmp_path / "audit.json"
    assert main(["--protocol", "v3", "--validation", str(source), "--kernel-checks", str(kern), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["overall"]["status"] != "PASS"


def test_v3_rhat_slightly_below_one_remains_valid(artifact_v3):
    artifact_v3["sims"][0]["diagnostics"]["alpha"]["rhat"] = 0.9995
    assert cell(audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH"))["status"] == "PASS"


def test_v3_invalid_rhat_does_not_hide_numeric_failure(artifact_v3):
    artifact_v3["sims"][0]["diagnostics"]["alpha"]["rhat"] = -1.0
    for row in artifact_v3["sims"][:100]:
        row["mean"] += 2
    assert cell(audit_validation(artifact_v3, protocol="v3", prereg_status="MATCH"))["status"] == "FAILED"


def test_v3_huge_json_integer_is_typed_invalid(tmp_path, artifact_v3):
    from audit_h2 import PANELS
    record = _kernel_record()
    record["reference"][PANELS[0]]["v3"]["alpha"]["gibbs_ess"] = 10 ** 400
    assert audit_kernel_checks(record, protocol="v3")["status"] == "INVALID"
    source = tmp_path / "val.json"
    source.write_text(json.dumps(artifact_v3))
    kern = tmp_path / "kern.json"
    kern.write_text(json.dumps(record))
    out = tmp_path / "audit.json"
    assert main(["--protocol", "v3", "--validation", str(source), "--kernel-checks", str(kern), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["overall"]["status"] != "PASS"
