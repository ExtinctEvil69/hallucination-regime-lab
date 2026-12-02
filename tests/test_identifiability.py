"""Fail-closed regression tests for the identifiability-map runner (review rounds 6-7)."""
import json
import time

import numpy as np
import pytest

from regime_lab.evaluation import identifiability as I


def slow_job(x):                       # module-level so spawned workers can import it
    time.sleep(5)
    return x


def quick_job(x):
    return x * 2


SID = {"protocol_sha256": "0" * 64, "kernel": "v3", "schedule": [2, 30, 30], "pop_reps": 2}


# ---------------------------------------------------------------- grid, seeds, nesting
def test_grid_is_locked_lexicographic_32_cells():
    assert len(I.CELLS) == 32
    assert I.CELLS[0] == {"pi": 0.06, "N": 500, "T": 6, "gamma": 0.0, "tau": 0.0}
    assert I.CELLS[1]["tau"] == 1.5 and I.CELLS[2]["gamma"] == 1.0 and I.CELLS[4]["T"] == 12 and I.CELLS[8]["N"] == 2000
    assert I.CELLS[16]["pi"] == 0.15
    assert I.ARM_A_CELL == {0: 1, 1: 3} and I.ARM_CODE == {"grid": 0, "mechB": 1}


def test_seed_streams_are_distinct_and_locked():
    assert I.data_seed("grid", 5, 7) == [4049, 1, 5, 7] and I.data_seed("mechB", 1, 7) == [4049, 2, 1, 7]
    assert I.ape_seed("grid", 5, 7) == [4049, 4, 0, 5, 7] and I.ape_seed("mechB", 1, 7) == [4049, 4, 1, 1, 7]
    assert I.fit_seed("grid", 5, 7) == int(np.random.SeedSequence([4049, 3, 0, 5, 7]).generate_state(1)[0])
    assert I.fit_seed("grid", 1, 0) != I.fit_seed("mechB", 1, 0)


def test_nested_panels():
    P12 = I.panel(2000, 12); P6 = I.panel(500, 6)
    for k in P6:
        assert np.array_equal(P6[k], P12[k][:500, :6])


def test_arm_shards_never_collide():
    assert I.shard_path("grid", 1, 0) != I.shard_path("mechB", 1, 0)


def test_waves_are_balanced_replicate_major():
    cal = {"cells": [{"alpha": -3.0} for _ in I.CELLS]}
    W = I.grid_waves(cal, SID, 0)
    assert len(W) == I.REPS and all(len(w) == 32 for w in W)
    assert all({j["rep"] for j in w} == {r} and [j["cell"] for j in w] == list(range(32)) for r, w in enumerate(W))


# ---------------------------------------------------------------- protocol and spec
def test_runner_refuses_without_locked_protocol(tmp_path):
    spec = dict(I.SPEC, protocol=str(tmp_path / "missing.md"), protocol_sha_file=str(tmp_path / "missing.sha256"))
    with pytest.raises(SystemExit):
        I.check_protocol(spec)


def test_protocol_hash_mismatch_refused(tmp_path):
    p = tmp_path / "p.md"; p.write_text("locked"); h = tmp_path / "p.sha256"; h.write_text("f" * 64 + "  p.md\n")
    with pytest.raises(SystemExit):
        I.check_protocol(dict(I.SPEC, protocol=str(p), protocol_sha_file=str(h)))


def test_hard_stop_cannot_exceed_locked_maximum():
    with pytest.raises(ValueError):
        I.run(hard_stop_h=12.5)


# ---------------------------------------------------------------- deadline behaviour
def test_deadline_terminates_running_wave_without_waiting():
    t0 = time.time()
    ok, out = I.run_waves(slow_job, [[1, 2, 3]], workers=3, deadline=time.time() + 1.0, log=lambda m: None)
    assert ok is False and out == [] and time.time() - t0 < 4.5          # did not wait for the 5 s jobs


def test_deadline_before_wave_and_normal_completion():
    ok, out = I.run_waves(quick_job, [[1, 2], [3]], workers=2, deadline=time.time() + 60, log=lambda m: None)
    assert ok and out == [[2, 4], [6]]
    ok, out = I.run_waves(quick_job, [[1]], workers=1, deadline=time.time() - 1, log=lambda m: None)
    assert ok is False and out == []


def _job(tmp_path, **kw):
    j = I.make_job("grid", 3, 0, -3.5, dict(SID), time.time() + 600)
    j.update(kw); j["shards_dir"] = str(tmp_path)
    return j


def test_fit_one_never_publishes_after_deadline(tmp_path):
    j = _job(tmp_path, deadline=time.time() - 1)
    assert I.fit_one(j)["status"] == "late" and not list(tmp_path.iterdir())


def test_fit_one_writes_bound_shard_and_validates_on_resume(tmp_path):
    j = _job(tmp_path)
    assert I.fit_one(j)["status"] in ("done", "failed")
    rec = json.load(open(tmp_path / "grid_3_0.json"))
    assert rec["spec"] == SID and rec["fit_seed"] == I.fit_seed("grid", 3, 0) and rec["ape_seed"] == [4049, 4, 0, 3, 0]
    assert rec["failed"] is None and set(rec["diagnostics"]) == set(I.ESTIMANDS)
    assert I.fit_one(j)["status"] == "exists"                                     # never refit / overwrite
    stale = dict(j, spec=dict(SID, schedule=[4, 1000, 8000]))                     # spec changed -> fail closed
    with pytest.raises(ValueError):
        I.fit_one(stale)


# ---------------------------------------------------------------- shard directory validation
def _fake_rec(job, gm=0.0, failed=None, gate=True):
    d = {k: {"rhat": 1.0, "ess_bulk": 1000.0, "ess_tail": 900.0} for k in I.ESTIMANDS}
    r = I.identity(job)
    r.update({"failed": failed, "gamma_mean": gm, "gamma_lo": gm - .5, "gamma_hi": gm + .5, "cover": True, "excl0_pos": False,
              "excl0_neg": False, "tau_median": 1.0, "ape_existing_mean": .1, "ape_true": .1, "diagnostics": d,
              "conv_gate": gate, "H": 10, "H1": 1, "HH": 1, "prevalence": .06, "n_dossiers": 500})
    return r


@pytest.fixture
def shard_dir(tmp_path, monkeypatch):
    out = tmp_path / "out"; sh = out / "shards"; sh.mkdir(parents=True)
    monkeypatch.setattr(I, "OUT", out); monkeypatch.setattr(I, "SHARDS", sh)
    json.dump({"spec": SID, "cells": [{"index": i, **c, "alpha": -3.0} for i, c in enumerate(I.CELLS)]}, open(out / "calibration.json", "w"))
    return sh


def test_load_shards_rejects_unexpected_mismatched_and_reports_missing(shard_dir):
    jobs = I.expected_jobs(SID)
    j = jobs["grid_0_0.json"]
    json.dump(_fake_rec(j), open(shard_dir / "grid_0_0.json", "w"))
    recs, missing = I.load_shards(SID)
    assert len(recs) == 1 and len(missing) == 32 * I.REPS - 1                       # missing are reported
    json.dump(_fake_rec(j), open(shard_dir / "grid_0_1.json", "w"))                  # body says rep 0, name says rep 1
    with pytest.raises(ValueError):
        I.load_shards(SID)
    (shard_dir / "grid_0_1.json").unlink()
    (shard_dir / "notes.txt").write_text("x")                                       # unexpected file
    with pytest.raises(ValueError):
        I.load_shards(SID)
    (shard_dir / "notes.txt").unlink()
    bad = _fake_rec(j); bad["data_seed"] = [1, 2, 3]                                 # identity mismatch
    json.dump(bad, open(shard_dir / "grid_0_0.json", "w"))
    with pytest.raises(ValueError):
        I.load_shards(SID)


def test_stale_calibration_rejected(shard_dir):
    with pytest.raises(ValueError):
        I.expected_jobs(dict(SID, kernel="v2"))


# ---------------------------------------------------------------- labels, intervals, B-minus-A
def test_wilson_and_sides():
    lo, hi = I.wilson(95, 100)
    assert 0.88 < lo < 0.90 and 0.97 < hi < 0.99
    assert I._side(0.91, 0.99, ok_lo=0.90) == "pass" and I._side(0.80, 0.89, ok_lo=0.90) == "fail"
    assert I._side(0.85, 0.95, ok_lo=0.90) == "unclear"
    assert I._side(-0.05, 0.05, -0.1, 0.1) == "pass" and I._side(0.11, 0.2, -0.1, 0.1) == "fail"


def _cell(n, gm_sd=0.1, mu=0.0, gate=True, seed=0):
    rng = np.random.default_rng(seed)
    return [dict(_fake_rec(I.make_job("grid", 0, r, -3.0, SID, 0), gm=float(rng.normal(mu, gm_sd)), gate=gate)) for r in range(n)]


def test_labels_fail_closed_and_report_completed_identities():
    good = _cell(100)
    s = I.summarize_cell(good, 0.0, 0.06)
    assert s["label"] == "informative" and s["completed_reps"] == list(range(100))
    assert I.summarize_cell(good[:99], 0.0)["label"] == "incomplete"
    failed = good[:94] + [dict(good[0], rep=94 + i, failed="x", conv_gate=False) for i in range(6)]
    assert I.summarize_cell(failed, 0.0)["label"] == "incomplete"
    assert I.summarize_cell(_cell(100, mu=0.3), 0.0)["label"] == "not informative"
    s = I.summarize_cell(_cell(100, gate=False), 0.0)
    assert s["label"] == "not informative" and s["gate_fraction"] == 0.0


def test_per_estimand_wilson_and_defined_only_medians():
    cell = _cell(100)
    cell[0]["diagnostics"]["tau"] = {"rhat": None, "ess_bulk": None, "ess_tail": None}
    e = I.summarize_cell(cell, 0.0)["per_estimand"]["tau"]
    assert e["undefined_ess_bulk"] == 1 and e["undefined_rhat"] == 1 and e["median_ess_bulk"] == 1000.0
    assert len(e["rhat_ok_wilson"]) == 2 and len(e["ess_bulk_ok_wilson"]) == 2 and e["frac_rhat_ok"] == 0.99


def test_b_minus_a_reports_se_for_every_quantity():
    A = _cell(100, seed=1); B = _cell(100, mu=0.2, seed=2)
    r = I.b_minus_a(A, B, 0.0)
    assert r["available"] and set(r["point"]) == set(r["se"]) and all(v is not None and v >= 0 for v in r["se"].values())
    assert abs(r["point"]["bias"] - 0.2) < 0.06 and r["r_A_se"] >= 0


def test_arm_B_calibration_matches_target():
    P = I.panel(500, 6)
    a1, solved = I.calibrate_alpha1(0.04, P)
    assert abs(solved - 0.04) < 1e-9
    Y, d, q = I.simulate(P, -3.0, 0.0, 1.5, np.random.default_rng(0), init="B", alpha1=a1)
    assert abs(Y[:, 0].mean() - 0.04) < 0.03
