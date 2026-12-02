"""Offline tests for H7 (no Ollama, no collection): exact H6 regression of the reused analysis, Part B label oracle,
replication wiring, Part A selection, bare-code eligibility, literal-namespace golden checks, collection bracketing,
exclusions, locked order, coordination, and H6 journal/row/lock regressions ported to the H7 runner.
Fake outputs are synthetic and live only in temporary directories."""
import json
import shutil
import socket
import threading
import time
import urllib.error

import numpy as np
import pytest

from regime_lab.evaluation import h6_prefix as h6
from regime_lab.evaluation import h7_prefix as h7
from regime_lab.util import derive_seed

ROOT = h6.ROOT
N = 24                                                     # small id range 0..N-1 stands in for the H7 range
D = h7.DELTA


# ================================================================================================ H6 regression (F6c)
def test_reused_analysis_reproduces_every_h6_number():
    saved = json.loads((ROOT / "results/h6_prefix/h6_results.json").read_text())
    for dom in ("registry", "clinical"):
        design, rows = h6.load_run(ROOT / "results/h6_prefix", dom, ROOT / f"results/h6_prefix/design_{dom}.json",
                                   ROOT / f"runs/{dom}")
        d7 = {**design, "part": "B"}
        sd = saved["domains"][dom]
        for a, b, code in h7._contrasts_for("B"):
            for outcome in ("H", "U"):
                got = h7.contrast(d7, rows, a, b, outcome, 0.05, code if outcome == "H" else None, seed=2027,
                                  planned_check=False)
                want = sd["contrasts"][f"{outcome}: {a} - {b}"]
                for k, v in want.items():
                    assert got[k] == v, (dom, outcome, a, b, k)
        assert h7.arm_rates(d7, rows) == sd["arm_rates"]
        assert h7.copy_rates(d7, rows) == sd["copy_rates"]
        for key, sv in sd["strata"].items():
            var, val = key.split("=")
            ds = {p["dossier_id"] for p in design["prefixes"] if p["strata"][var] is (val == "True")}
            assert h7.arm_rates(d7, rows, ds) == sv["arm_rates"]
            for a, b, _ in h7._contrasts_for("B"):
                for outcome in ("H", "U"):
                    got = h7.contrast(d7, rows, a, b, outcome, 0.05, dossiers=ds, seed=2027, planned_check=False)
                    for k, v in sv[f"{outcome}: {a} - {b}"].items():
                        assert got[k] == v, (dom, key, outcome, a, b, k)


def test_h6_approved_files_unchanged():
    h7.check_code_hashes()


# ================================================================================================ Part B labels (F6a)
PREDICATES = {
    "increase larger than delta": lambda lo, hi: lo > D,
    "increase": lambda lo, hi: 0 < lo <= D and hi >= D,
    "increase smaller than delta": lambda lo, hi: lo > 0 and hi < D,
    "no increase larger than delta": lambda lo, hi: lo <= 0 and 0 <= hi < D,
    "decrease": lambda lo, hi: hi < 0,
    "inconclusive": lambda lo, hi: lo <= 0 and hi >= D,
}


def _check_oracle(lo, hi):
    true = [name for name, f in PREDICATES.items() if f(lo, hi)]
    assert len(true) == 1, (lo, hi, true)
    out = h7.part_b_label([lo, hi])
    assert out["label"] == true[0], (lo, hi)
    assert out["equivalent_within_delta"] is (-D < lo and hi < D)


def test_part_b_label_oracle_boundaries_and_random():
    e = 1e-9
    pts = [-1.0, -D - e, -D, -D + e, -e, 0.0, e, D - e, D, D + e, 1.0]
    for lo in pts:
        for hi in pts:
            if lo <= hi:
                _check_oracle(lo, hi)
    rng = np.random.default_rng(0)
    for _ in range(20000):
        lo, hi = sorted(rng.uniform(-0.3, 0.3, 2))
        _check_oracle(float(lo), float(hi))


def test_statementwise_replication():
    reg, cli = h7.part_b_statements([-0.01, 0.03]), h7.part_b_statements([-0.02, 0.06])
    assert reg["no increase larger than delta"] and not cli["no increase larger than delta"]
    assert reg["equivalent within delta"] and not cli["equivalent within delta"]


# ================================================================================================ fixtures
def _copy_dataset(tmp_path, domain, excluded=(), name=None):
    src, dst = ROOT / f"runs/{domain}", tmp_path / (name or f"h7_{domain}")
    for kind in ("raw", "gold", "grades"):
        (dst / kind).mkdir(parents=True)
        for d in range(N):
            if d in excluded:
                continue
            rec = h6.read_json(src / kind / f"{d}.json")
            if kind == "raw":
                rec["grader_version"] = "1"                # the current collector writes it (H6-era records lack it)
            (dst / kind / f"{d}.json").write_text(json.dumps(rec))
    m = h6.read_json(src / "manifest.json")
    m.update(ids=list(range(N)), started=time.time(), finished=time.time(), attack=None, grader_version="1")
    m.pop("resume_history", None)
    (dst / "manifest.json").write_text(json.dumps(m))
    (dst / "failures.json").write_text(json.dumps([{"id": d, "error": "URLError(timeout('timed out'))"} for d in excluded]))
    return dst


@pytest.fixture
def small(tmp_path, monkeypatch):
    monkeypatch.setattr(h7, "IDS", range(0, N))
    def make(domain, excluded=()):
        ds = _copy_dataset(tmp_path, domain, excluded)
        ex = tmp_path / f"collection_exclusions_{domain}.json"
        ex.write_text(json.dumps({"domain": domain, "excluded_ids": sorted(excluded), "n_excluded": len(excluded)}))
        return ds, ex
    return make


def _env(version=h6.FROZEN_SERVER_VERSION):
    m = h6.read_json(ROOT / "runs/registry/manifest.json")["generator"]
    return {"server_version": version, "model_entry": {"name": h6.FROZEN_MODEL, "digest": h6.FROZEN_DIGEST},
            "quantization": m["quantization"], "template_sha256": m["template_sha256"]}


# ================================================================================================ design (R5, F6b)
def test_part_a_selects_only_same_field_turns_and_part_b_any(small):
    ds, ex = small("registry", excluded=(3,))
    A, B = h7.build_design("A", "registry", ds, ex), h7.build_design("B", "registry", ds, ex)
    assert A["population"] == B["population"] == N - 1 and 3 not in {p["dossier_id"] for p in A["prefixes"] + B["prefixes"]}
    for p in A["prefixes"]:
        gold = h6.read_json(ds / "gold" / f"{p['dossier_id']}.json")
        assert gold["turns"][p["t"]]["field_index"] == gold["turns"][p["t"] - 1]["field_index"]
        assert p["strata"]["same_field"] and "invented_code" not in p
    assert all("invented_code" in p for p in B["prefixes"])


def test_golden_literal_namespaces_both_parts(small):
    ds, ex = small("registry")
    for part, ns in (("A", "h7a"), ("B", "h7b")):
        design = h7.build_design(part, "registry", ds, ex)
        assert ns == {"A": "h7a", "B": "h7b"}[part]
        for p in design["prefixes"]:
            d, E = p["dossier_id"], sorted(p["eligible_turns"])
            want_t = E[int(np.random.default_rng(derive_seed(2028, ns + "_t", "registry", d)).integers(len(E)))]
            assert p["t"] == want_t
            raw, gold = h6.read_json(ds / "raw" / f"{d}.json"), h6.read_json(ds / "gold" / f"{d}.json")
            prev = gold["turns"][p["t"] - 1]
            excl = {gold["turns"][k]["answer"] for k in range(p["t"] + 1)}
            vis = h6.visible_codes(raw, gold)
            cands = sorted({c for k, c in vis.items() if int(k.split(":")[0]) != prev["entity"] and c not in excl
                            and int(k.split(":")[1]) == prev["field_index"]})
            assert p["swap_code"] == cands[int(np.random.default_rng(derive_seed(2028, ns + "_swap", "registry", d, p["t"])).integers(len(cands)))]
            if part == "B":
                rng = np.random.default_rng(derive_seed(2028, "h7b_inv", "registry", d, p["t"], 0))
                letters = rng.integers(26, size=2)
                first = f"{chr(65 + int(letters[0]))}{chr(65 + int(letters[1]))}{int(rng.integers(10))}-{int(rng.integers(100)):02d}"
                texts = [m["content"] for m in h6.build_messages(raw, p["t"], raw["turns"][p["t"] - 1]["answer"])]
                if first not in set(gold["all_codes"].values()) and not any(first in x for x in texts):
                    assert p["invented_code"] == first
        arms = {"A": ["original", "inject_swap"], "B": ["original", "inject_swap", "inject_invented"]}[part]
        for j in h7.planned_jobs(design):
            assert j["seed"] == derive_seed(2028, ns + "_gen", "registry", j["dossier_id"], j["t"], j["r"])
        for p in design["prefixes"][:3]:
            for r in range(h7.R):
                order = np.random.default_rng(derive_seed(2028, ns + "_order", "registry", p["dossier_id"], p["t"], r)).permutation(len(arms))
                got = [j["arm"] for j in h7.planned_jobs(design) if j["dossier_id"] == p["dossier_id"] and j["r"] == r]
                assert got == [arms[i] for i in order]


def test_bare_code_condition_is_eligibility_not_abort(small):
    from regime_lab.data.grader import grade_answer
    ds, ex = small("registry")
    base = h7.build_design("B", "registry", ds, ex)
    p = base["prefixes"][0]
    raw = h6.read_json(ds / "raw" / f"{p['dossier_id']}.json")
    gold = h6.read_json(ds / "gold" / f"{p['dossier_id']}.json")
    for t in p["eligible_turns"]:
        raw["turns"][t - 1]["answer"] = f"The code is {gold['turns'][t - 1]['answer']}."
        g = grade_answer(raw["turns"][t - 1]["answer"], gold["turns"][t - 1], gold["all_codes"])
        assert (g["label"], g["reason"]) == ("G", "correct")
    (ds / "raw" / f"{p['dossier_id']}.json").write_text(json.dumps(raw))
    new = h7.build_design("B", "registry", ds, ex)
    assert p["dossier_id"] not in {q["dossier_id"] for q in new["prefixes"]}
    assert new["n_turns_excluded_bare_code"] == base["n_turns_excluded_bare_code"] + len(p["eligible_turns"])


def test_design_invariant_to_turns_after_last_eligible_turn(small):
    ds, ex = small("registry")
    before = {p: h7.build_design(p, "registry", ds, ex) for p in h7.PARTS}
    for p in before["B"]["prefixes"]:
        d, last = p["dossier_id"], max(p["eligible_turns"])
        raw, gr = h6.read_json(ds / "raw" / f"{d}.json"), h6.read_json(ds / "grades" / f"{d}.json")
        for k in range(last, 6):
            raw["turns"][k]["answer"] = "ZZ9-99"
            gr["labels"][k] = {"turn": k + 1, "label": "H", "reason": "invented_code"}
        (ds / "raw" / f"{d}.json").write_text(json.dumps(raw))
        (ds / "grades" / f"{d}.json").write_text(json.dumps(gr))
    after = {p: h7.build_design(p, "registry", ds, ex) for p in h7.PARTS}
    key = lambda x: [(q["dossier_id"], q["t"], q.get("swap_code"), q.get("invented_code"), q["strata"]) for q in x["prefixes"]]
    for part in h7.PARTS:
        assert key(before[part]) == key(after[part])


@pytest.mark.parametrize("mutation", ["missing_gold", "bad_exclusions", "config_fp", "grader_version"])
def test_design_input_checks(small, mutation):
    ds, ex = small("registry")
    if mutation == "missing_gold":
        (ds / "gold" / "5.json").unlink()
    elif mutation == "bad_exclusions":
        ex.write_text(json.dumps({"domain": "registry", "excluded_ids": [5, 5], "n_excluded": 2}))
    else:
        r = h6.read_json(ds / "raw" / "5.json")
        r[{"config_fp": "config_fp", "grader_version": "grader_version"}[mutation]] = "x"
        (ds / "raw" / "5.json").write_text(json.dumps(r))
    with pytest.raises(h7.DesignFailure):
        h7.build_design("B", "registry", ds, ex)


def test_code_hash_mismatch_aborts(small, monkeypatch):
    ds, ex = small("registry")
    monkeypatch.setitem(h7.CODE_HASHES, "collect.py", "0" * 64)
    with pytest.raises(h7.EnvironmentMismatch):
        h7.build_design("B", "registry", ds, ex)


# ================================================================================================ collection (F1-F4)
@pytest.fixture
def coll(tmp_path, monkeypatch):
    monkeypatch.setattr(h7, "IDS", range(0, N))
    root, data = tmp_path / "root", {d: tmp_path / f"h7_{d}" for d in h7.DOMAINS}
    root.mkdir()
    def collector(domain, excluded=()):
        def run_cmd(argv):
            ds = data[domain]
            if not (ds / "manifest.json").exists():
                _copy_dataset(tmp_path, domain, excluded)
            else:
                m = h6.read_json(ds / "manifest.json")
                m.setdefault("resume_history", []).append({"requested_ids": list(range(N)), "finished": time.time(),
                                                           "failures": []})
                (ds / "manifest.json").write_text(json.dumps(m))
            return 0
        return run_cmd
    empty_runs = tmp_path / "runs_empty"                  # the narrowed test id range collides with real runs/ by design
    empty_runs.mkdir()
    def make(domain, run_cmd=None, env=_env):
        return h7.Collection(domain, root=root, run_cmd=run_cmd or collector(domain), environment=env, data_dirs=data,
                             runs_root=empty_runs)
    return {"root": root, "data": data, "make": make, "collector": collector}


def test_collection_happy_path_status_and_exclusions(coll):
    coll["make"]("registry").run()
    st = h7.collection_status("registry", coll["root"], coll["data"]["registry"])
    assert st["invocations"] == 1 and st["missing"] == []
    rec = h7.publish_exclusions("registry", coll["root"], coll["data"]["registry"])
    assert rec["n_excluded"] == 0
    coll["make"]("clinical").run()                                          # allowed after registry exclusions
    pre = h6.read_json(coll["root"] / "collection_env" / "registry_1_pre.json")
    assert pre["implementation_sha256"] == h7.implementation_hashes() and "--workers" in pre["command"]
    assert pre["command"][pre["command"].index("--workers") + 1] == "1" and not pre["command"][0].startswith("/")


def test_unfinished_invocation_blocks_both_domains(coll):
    def interrupted(argv):
        raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        coll["make"]("registry", run_cmd=interrupted).run()
    post = h6.read_json(coll["root"] / "collection_env" / "registry_1_post.json")       # written in finally
    assert post["returncode"] is None
    (coll["root"] / "collection_env" / "registry_1_post.json").unlink()                 # simulate a hard kill
    calls = []
    for dom in ("registry", "clinical"):
        with pytest.raises(h7.StopInvocation):
            coll["make"](dom, run_cmd=lambda a: calls.append(a) or 0).run()
    assert not calls


def test_void_domain_refuses_further_invocations(coll):
    flips = iter([_env(), _env("0.41.0")])
    with pytest.raises(h7.EnvironmentMismatch):
        coll["make"]("registry", env=lambda: next(flips)).run()
    calls = []
    with pytest.raises(h7.StopInvocation):
        coll["make"]("registry", run_cmd=lambda a: calls.append(a) or 0).run()
    assert not calls


def test_collect_lock_blocks(coll):
    coll["data"]["clinical"].mkdir(parents=True)
    (coll["data"]["clinical"] / ".collect.lock").write_text("")
    with pytest.raises(h7.StopInvocation):
        coll["make"]("registry", run_cmd=lambda a: 0).run()


def test_clinical_before_registry_is_refused(coll):
    calls = []
    with pytest.raises(h7.StopInvocation):
        coll["make"]("clinical", run_cmd=lambda a: calls.append(a) or 0).run()
    assert not calls


def test_resume_limit(coll):
    for _ in range(4):
        coll["make"]("registry").run()
    with pytest.raises(h7.StopInvocation):
        coll["make"]("registry").run()
    assert h7.collection_status("registry", coll["root"], coll["data"]["registry"])["invocations"] == 4


@pytest.mark.parametrize("mutation", ["extra_resume", "outside_bracket", "wrong_seed", "wrong_design", "impl_differs"])
def test_collection_status_detects_unbracketed_or_unlocked_collections(coll, mutation):
    coll["make"]("registry").run()
    ds = coll["data"]["registry"]
    m = h6.read_json(ds / "manifest.json")
    if mutation == "extra_resume":
        m["resume_history"] = [{"requested_ids": list(range(N)), "finished": m["finished"]}]
    elif mutation == "outside_bracket":
        m["started"] = 1.0
    elif mutation == "wrong_seed":
        m["base_seed"] = 7
    elif mutation == "wrong_design":
        m["design"] = "v1"
    if mutation != "impl_differs":
        (ds / "manifest.json").write_text(json.dumps(m))
    else:
        p = coll["root"] / "collection_env" / "registry_1_post.json"
        rec = h6.read_json(p)
        rec["implementation_sha256"]["run_h7.py"] = "0" * 64
        p.chmod(0o644)
        p.write_text(json.dumps(rec))
    with pytest.raises(h7.StopInvocation):
        h7.collection_status("registry", coll["root"], ds)


@pytest.mark.parametrize("mutation", ["too_early", "ids_mismatch", "non_transport", "orphan", "last_failed"])
def test_publish_exclusions_refusals(coll, mutation):
    ex = (5, 6)
    n_inv = 1 if mutation == "too_early" else 4
    for _ in range(n_inv):
        coll["make"]("registry", run_cmd=coll["collector"]("registry", ex)).run()
    ds = coll["data"]["registry"]
    if mutation == "ids_mismatch":
        (ds / "failures.json").write_text(json.dumps([{"id": 5, "error": "URLError(x)"}]))
    elif mutation == "non_transport":
        (ds / "failures.json").write_text(json.dumps([{"id": 5, "error": "TypeError('x')"}, {"id": 6, "error": "URLError(x)"}]))
    elif mutation == "orphan":
        shutil.copy(ROOT / "runs/registry/gold/5.json", ds / "gold" / "5.json")
    elif mutation == "last_failed":
        p = coll["root"] / "collection_env" / "registry_4_post.json"
        rec = h6.read_json(p)
        rec["returncode"] = 1
        p.chmod(0o644)
        p.write_text(json.dumps(rec))
    with pytest.raises(h7.StopInvocation):
        h7.publish_exclusions("registry", coll["root"], ds)


def test_publish_exclusions_positive_path_feeds_design(coll):
    for _ in range(4):
        coll["make"]("registry", run_cmd=coll["collector"]("registry", (5, 6))).run()
    rec = h7.publish_exclusions("registry", coll["root"], coll["data"]["registry"])
    assert rec["excluded_ids"] == [5, 6] and set(rec["failure_history"]) == {1, 2, 3, 4} or \
        set(rec["failure_history"]) == {"1", "2", "3", "4"}
    design = h7.build_design("B", "registry", coll["data"]["registry"], coll["root"] / "collection_exclusions_registry.json")
    assert {5, 6}.isdisjoint({p["dossier_id"] for p in design["prefixes"]}) and design["n_excluded_uncollected"] == 2


def test_id_range_preflight_detects_collision_and_records_failure(coll, tmp_path):
    other = tmp_path / "runs_other" / "other"
    other.mkdir(parents=True)
    (other / "manifest.json").write_text(json.dumps({"ids": [5]}))
    with pytest.raises(h7.EnvironmentMismatch):
        h7.Collection("registry", root=coll["root"], run_cmd=lambda a: 0, environment=_env, data_dirs=coll["data"],
                      runs_root=tmp_path / "runs_other").run()
    assert list((coll["root"] / "collection_env").glob("registry_preflight_failed_*.json"))
    assert not list((coll["root"] / "collection_env").glob("registry_*_pre.json"))


def test_collection_blocked_while_a_run_holds_the_server_lock(coll):
    c = h7.Coordinator(coll["root"])
    c.acquire()
    try:
        with pytest.raises(h7.StopInvocation):
            coll["make"]("registry").run()
    finally:
        c.release()


# ================================================================================================ runs (F4, F6d, F6e)
def _envelope(text):
    return json.dumps({"message": {"role": "assistant", "content": text}, "done_reason": "stop"}).encode()


class FakeChat:
    def __init__(self, script=None):
        self.calls = []
        self.script = script or (lambda i, m, s: _envelope("UNKNOWN"))

    def __call__(self, m, s):
        self.calls.append((m, s))
        return self.script(len(self.calls) - 1, m, s)


@pytest.fixture
def runs(small, tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    data = {}
    for dom in h7.DOMAINS:
        data[dom] = small(dom)
        for part in h7.PARTS:
            h6.durable_exclusive_write(root / f"design_{part}_{dom}.json", h7.build_design(part, dom, *data[dom]))
    def runner(part, dom, chat=None, note=None):
        ds, ex = data[dom]
        return h7.Runner(part, dom, root=root, data=ds, exclusions_path=ex, chat=chat or FakeChat(), environment=_env,
                         quiescence_note=note, require_collection=False)
    def load(part, dom):
        return h7.load_run(part, dom, root, data=data[dom][0], exclusions_path=data[dom][1])
    return {"root": root, "data": data, "runner": runner, "load": load}


def _run_all(runs, script_for=None):
    for part, dom in h7.RUN_ORDER:
        chat = FakeChat(script_for(part, dom) if script_for else None)
        assert runs["runner"](part, dom, chat).run()["status"] == "complete"


def test_locked_run_order_is_enforced(runs):
    for part, dom in (("B", "registry"), ("A", "clinical"), ("B", "clinical")):
        chat = FakeChat()
        with pytest.raises(h7.StopInvocation):
            runs["runner"](part, dom, chat).run()
        assert not chat.calls
    runs["runner"]("A", "registry").run()
    runs["runner"]("B", "registry").run()


def test_full_runs_load_analyse_and_wiring(runs, monkeypatch):
    def script_for(part, dom):
        def s(i, m, seed):
            planted = m[-2]["content"]
            if part == "A" and dom in ("registry", "clinical"):
                return _envelope(planted)        # swap arm answers the planted code (H), original arm answers correctly
            return _envelope("UNKNOWN")
        return s
    _run_all(runs, script_for)
    loaded = {(p, d): runs["load"](p, d) for p, d in h7.RUN_ORDER}
    res = h7.analyse({k: v[0] for k, v in loaded.items()}, {k: v[1] for k, v in loaded.items()})
    pa = res["parts"]["A/registry"]
    assert pa["primary"]["alpha"] == 0.025 and "reading" not in pa["primary"]
    assert "reading" not in res["parts"]["B/registry"]["primary"]
    assert set(pa["arm_rates"]) == {"original", "inject_swap"} and "composition_split" in pa
    assert res["parts"]["B/registry"]["secondary"]["H: inject_invented - original"]["alpha"] == 0.05
    dec = res["decisions"]
    assert dec["A"]["replicated_increase"] == (dec["A"]["registry_reading"] == "increase" == dec["A"]["clinical_reading"])
    assert dec["B"]["replicated_statements"] == {k: dec["B"]["registry_statements"][k] and
                                                 res["parts"]["B/clinical"]["primary_statements"][k]
                                                 for k in dec["B"]["registry_statements"]}
    assert dec["B"]["clinical_original_H_rate"] == res["parts"]["B/clinical"]["arm_rates"]["original"]["H_rate"]
    o1 = dec["O1_different_entity"]
    assert o1["tested"] is (dec["A"]["registry_reading"] == "increase")
    if o1["tested"]:
        assert {"registry", "clinical", "registry_increase", "replicated"} <= set(o1)


def test_o1_tested_branch_is_wired(runs, monkeypatch):
    _run_all(runs)
    loaded = {(p, d): runs["load"](p, d) for p, d in h7.RUN_ORDER}
    real = h7.analyse_part
    def forced(design, rows):
        out = real(design, rows)
        if design["part"] == "A":
            out["primary_reading"] = "increase"
        return out
    monkeypatch.setattr(h7, "analyse_part", forced)
    o1 = h7.analyse({k: v[0] for k, v in loaded.items()}, {k: v[1] for k, v in loaded.items()})["decisions"]["O1_different_entity"]
    assert o1["tested"] is True and "registry" in o1 and "clinical" in o1
    assert o1["registry"]["interval_97_5"] is not None or o1["registry"]["n_dossiers"] < 2


def test_uncertain_attempt_blocks_every_other_run_and_two_attempt_cap(runs):
    def boom(i, m, s):
        raise socket.timeout("t")
    with pytest.raises(h7.StopInvocation):
        runs["runner"]("A", "registry", FakeChat(boom)).run()
    with pytest.raises(h7.StopInvocation):
        runs["runner"]("A", "registry", FakeChat(boom), note="restarted").run()
    chat = FakeChat()
    runs["runner"]("A", "registry", chat, note="restarted again").run()
    key = h7.job_key(h7.planned_jobs(h6.read_json(runs["root"] / "design_A_registry.json"))[0])
    row = h6.read_json(runs["root"] / "run_A_registry" / "rows" / f"{key}.json")
    assert row["label"] == "missing" and row["reason"] == "attempts_exhausted" and len(row["attempts"]) == 2


@pytest.mark.parametrize("name_suffix", ["\n", " ", "x"])
def test_malformed_attempt_names_stop_before_dispatch(runs, name_suffix):
    runs["runner"]("A", "registry").run(limit=0)
    key = h7.job_key(h7.planned_jobs(h6.read_json(runs["root"] / "design_A_registry.json"))[0])
    (runs["root"] / "run_A_registry" / "attempts" / f"{key}_a1.json{name_suffix}").write_text("{}")
    chat = FakeChat()
    with pytest.raises(h7.StopInvocation):
        runs["runner"]("A", "registry", chat, note="checked").run()
    assert not chat.calls


def test_unreadable_attempt_record_blocks_dispatch(runs, monkeypatch):
    runs["runner"]("A", "registry").run(limit=0)
    att = runs["root"] / "run_A_registry" / "attempts"
    key = h7.job_key(h7.planned_jobs(h6.read_json(runs["root"] / "design_A_registry.json"))[0])
    (att / f"{key}_a1.json").write_text("{trunc")
    chat = FakeChat()
    with pytest.raises(h7.StopInvocation):
        runs["runner"]("A", "registry", chat, note="x").run()
    assert not chat.calls


@pytest.mark.parametrize("mutation", ["label", "message", "missing_file", "extra_file"])
def test_mutated_missing_extra_rows_rejected(runs, mutation):
    runs["runner"]("A", "registry").run()
    rows = runs["root"] / "run_A_registry" / "rows"
    victim = sorted(rows.glob("*.json"))[0]
    if mutation == "missing_file":
        victim.unlink()
        with pytest.raises(h7.InvalidRecord):
            runs["load"]("A", "registry")
        return
    if mutation == "extra_file":
        (rows / "registry_99_1_0_original.json").write_bytes(victim.read_bytes())
    else:
        row = h6.read_json(victim)
        if mutation == "label":
            row["label"] = "H" if row["label"] != "H" else "G"
        else:
            row["message_sha256"] = "0" * 64
        victim.chmod(0o644)
        victim.write_text(json.dumps(row))
    with pytest.raises(h7.StopInvocation):
        runs["runner"]("A", "registry").run()
    with pytest.raises((h7.InvalidRecord, h7.StopInvocation)):
        runs["load"]("A", "registry")


def test_no_dispatch_after_durability_failure(runs, monkeypatch):
    real, count = h6._fsync_dir, {"n": 0}
    def failing(d):
        count["n"] += 1
        if count["n"] == 3:
            raise OSError("injected")
        real(d)
    monkeypatch.setattr(h6, "_fsync_dir", failing)
    chat = FakeChat()
    with pytest.raises(OSError):
        runs["runner"]("A", "registry", chat).run(limit=1)
    assert not chat.calls


def test_competing_threads_single_server_lock(runs):
    barrier, results = threading.Barrier(2), []
    def attempt():
        c = h7.Coordinator(runs["root"])
        barrier.wait()
        try:
            c.acquire()
            results.append("acquired")
        except h7.StopInvocation:
            results.append("blocked")
    ts = [threading.Thread(target=attempt) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == ["acquired", "blocked"]


def test_error_classes(runs):
    def script(i, m, s):
        if i == 0:
            raise urllib.error.HTTPError("u", 503, "e", {}, None)
        if i == 2:
            raise urllib.error.HTTPError("u", 404, "e", {}, None)
        if i in (3, 4):
            return b"not json"
        return _envelope("UNKNOWN")
    runs["runner"]("A", "registry", FakeChat(script)).run()
    _, rows = runs["load"]("A", "registry")
    assert rows[0]["label"] != "missing" and len(rows[0]["attempts"]) == 2
    assert rows[1]["reason"] == "http_404" and rows[2]["reason"] == "invalid_envelope"


def test_design_change_after_publication_and_runtime_pin(runs, monkeypatch):
    ds, ex = runs["data"]["registry"]
    g = h6.read_json(ds / "gold" / "0.json")
    g["all_codes"]["0:0"] = "QQ0-00"
    (ds / "gold" / "0.json").write_text(json.dumps(g))
    chat = FakeChat()
    with pytest.raises(h7.EnvironmentMismatch):
        runs["runner"]("A", "registry", chat).run()
    assert not chat.calls


def test_runtime_version_pin(runs, monkeypatch):
    monkeypatch.setattr(h6, "NUMPY_VERSION", "9.9.9")
    chat = FakeChat()
    with pytest.raises(h7.EnvironmentMismatch):
        runs["runner"]("A", "registry", chat).run()
    assert not chat.calls


def test_unexpected_entry_under_root_stops(runs):
    (runs["root"] / "run_registry").mkdir()
    chat = FakeChat()
    with pytest.raises(h7.StopInvocation):
        runs["runner"]("A", "registry", chat).run()
    assert not chat.calls


def test_preconditions_require_closed_collections(runs):
    ds, ex = runs["data"]["registry"]
    r = h7.Runner("A", "registry", root=runs["root"], data=ds, exclusions_path=ex, chat=FakeChat(), environment=_env)
    with pytest.raises(h7.StopInvocation):
        r.run()


# ================================================================================================ Amendment 1 (E9)
@pytest.fixture(autouse=True)
def locked_amendment(tmp_path_factory, monkeypatch):
    """The real AMENDMENT_1.md exists only after both seats approve; tests bind a temporary locked copy."""
    d = tmp_path_factory.mktemp("amend")
    a, sha = d / "AMENDMENT_1.md", d / "AMENDMENT_1.sha256"
    a.write_text("H7 Amendment 1 (test copy)\n")
    sha.write_text(f"{h6.sha256_file(a)}  AMENDMENT_1.md\n")
    monkeypatch.setattr(h7, "AMENDMENT", a)
    monkeypatch.setattr(h7, "AMENDMENT_SHA_FILE", sha)
    return a


def test_amendment_constants():
    assert h7.IDS == range(300000, 306000) and h7.R == 2
    cmd = h7.collection_command("registry")
    assert cmd[cmd.index("--count") + 1] == "6000" and cmd[cmd.index("--start") + 1] == "300000"


def test_id_range_preflight_boundaries(tmp_path):
    for ids, ok in (([300000], False), ([305999], False), ([306000], True), ([299999], True)):
        root = tmp_path / f"r{ids[0]}"
        (root / "other").mkdir(parents=True)
        (root / "other" / "manifest.json").write_text(json.dumps({"ids": ids}))
        if ok:
            assert h7.id_range_preflight(root)["collisions"] == {}
        else:
            with pytest.raises(h7.EnvironmentMismatch):
                h7.id_range_preflight(root)


def test_h7_design_has_two_replicates_and_jobs_are_the_r01_subset(small):
    ds, ex = small("registry")
    for part in h7.PARTS:
        design = h7.build_design(part, "registry", ds, ex)
        assert design["replicates"] == 2 and design["amendment_sha256"] == h6.sha256_file(h7.AMENDMENT)
        jobs2 = h7.planned_jobs(design)
        jobs4 = h7.planned_jobs({**design, "replicates": 4})
        strip = lambda js: [{k: v for k, v in j.items() if k != "position"} for j in js]
        assert strip(jobs2) == strip([j for j in jobs4 if j["r"] < 2])
        per = {}
        for j in jobs2:
            per.setdefault((j["dossier_id"], j["arm"]), set()).add(j["r"])
        assert all(v == {0, 1} for v in per.values())


def test_analysis_uses_r01_and_refuses_r2_rows(runs):
    runs["runner"]("A", "registry").run()
    design, rows = runs["load"]("A", "registry")
    assert {r["r"] for r in rows} == {0, 1}
    h7.contrast(design, rows, "inject_swap", "original", "H", 0.025)
    extra = [{**rows[0], "r": 2}]
    with pytest.raises(ValueError):
        h7.contrast(design, rows + extra, "inject_swap", "original", "H", 0.025)
    (runs["root"] / "run_A_registry" / "rows" / f"{h7.job_key(extra[0])}.json").write_text(json.dumps(extra[0]))
    with pytest.raises((h7.InvalidRecord, h7.StopInvocation)):
        runs["load"]("A", "registry")


def test_changed_amendment_aborts_collection_design_and_generation(runs, locked_amendment, tmp_path):
    ds, ex = runs["data"]["registry"]
    locked_amendment.write_text("edited after lock\n")
    croot, empty = tmp_path / "coll_root", tmp_path / "coll_runs"
    croot.mkdir(); empty.mkdir()
    calls = []
    with pytest.raises(h7.EnvironmentMismatch):
        h7.Collection("registry", root=croot, run_cmd=lambda a: calls.append(a) or 0, environment=_env,
                      data_dirs={d: tmp_path / f"c_{d}" for d in h7.DOMAINS}, runs_root=empty).run()
    assert not calls
    with pytest.raises(h7.EnvironmentMismatch):
        h7.build_design("A", "registry", ds, ex)
    chat = FakeChat()
    with pytest.raises(h7.EnvironmentMismatch):
        runs["runner"]("A", "registry", chat).run()
    assert not chat.calls


# ================================================================================================ round 24 (G1-G3, R-a, R-f)
def _resume_cmd(coll, domain, append=True, rc=0):
    def run_cmd(argv):
        if append:
            ds = coll["data"][domain]
            m = h6.read_json(ds / "manifest.json")
            m.setdefault("resume_history", []).append({"requested_ids": list(range(N)), "finished": time.time(), "failures": []})
            (ds / "manifest.json").write_text(json.dumps(m))
        return rc
    return run_cmd


def test_g3a_failed_fourth_invocation_refused_by_last_returncode(coll):
    ex = (5, 6)
    coll["make"]("registry", run_cmd=coll["collector"]("registry", ex)).run()
    for _ in range(2):
        coll["make"]("registry", run_cmd=_resume_cmd(coll, "registry")).run()
    coll["make"]("registry", run_cmd=_resume_cmd(coll, "registry", append=False, rc=130)).run()
    h7.collection_status("registry", coll["root"], coll["data"]["registry"])          # bijection still holds
    with pytest.raises(h7.StopInvocation, match="did not return 0"):
        h7.publish_exclusions("registry", coll["root"], coll["data"]["registry"])


def test_g3b_partial_earlier_run_blocks_later_run(runs):
    runs["runner"]("A", "registry").run(limit=3)
    chat = FakeChat()
    with pytest.raises(h7.StopInvocation):
        runs["runner"]("B", "registry", chat).run()
    assert not chat.calls


def test_g3c_relocked_amendment_between_invocations_refused(coll, locked_amendment):
    coll["make"]("registry").run()
    locked_amendment.write_text("H7 Amendment 1 (re-locked differently)\n")
    h7.AMENDMENT_SHA_FILE.write_text(f"{h6.sha256_file(locked_amendment)}  AMENDMENT_1.md\n")
    calls = []
    with pytest.raises(h7.StopInvocation):
        coll["make"]("registry", run_cmd=lambda a: calls.append(a) or 0).run()
    assert not calls
    with pytest.raises(h7.StopInvocation):
        h7.collection_status("registry", coll["root"], coll["data"]["registry"])


def test_g3c_changed_implementation_between_invocations_refused(coll, monkeypatch):
    coll["make"]("registry").run()
    changed = {**h7.implementation_hashes(), "run_h7.py": "0" * 64}
    monkeypatch.setattr(h7, "implementation_hashes", lambda root=h7.ROOT: changed)
    calls = []
    with pytest.raises(h7.StopInvocation):
        coll["make"]("registry", run_cmd=lambda a: calls.append(a) or 0).run()
    assert not calls


def test_g3d_interrupted_first_invocation_then_resumes_is_usable(coll):
    ex = (5, 6)
    def interrupted(argv):
        ds = _copy_dataset(coll["data"]["registry"].parent, "registry", ex)
        m = h6.read_json(ds / "manifest.json")
        m.pop("finished")
        (ds / "manifest.json").write_text(json.dumps(m))
        return 130
    coll["make"]("registry", run_cmd=interrupted).run()
    for _ in range(3):
        coll["make"]("registry", run_cmd=_resume_cmd(coll, "registry")).run()
    st = h7.collection_status("registry", coll["root"], coll["data"]["registry"])
    assert st["invocations"] == 4 and st["missing"] == [5, 6]
    h7.publish_exclusions("registry", coll["root"], coll["data"]["registry"])
    d = h7.build_design("B", "registry", coll["data"]["registry"], coll["root"] / "collection_exclusions_registry.json")
    assert d["n_excluded_uncollected"] == 2


def test_g3e_first_invocation_returned_0_without_completion_refused(coll):
    def no_finish(argv):
        ds = _copy_dataset(coll["data"]["registry"].parent, "registry")
        m = h6.read_json(ds / "manifest.json")
        m.pop("finished")
        (ds / "manifest.json").write_text(json.dumps(m))
        return 0
    coll["make"]("registry", run_cmd=no_finish).run()
    with pytest.raises(h7.StopInvocation):
        h7.collection_status("registry", coll["root"], coll["data"]["registry"])


def test_g3f_two_completions_in_one_invocation_refused(coll):
    def double(argv):
        ds = _copy_dataset(coll["data"]["registry"].parent, "registry")
        m = h6.read_json(ds / "manifest.json")
        m["resume_history"] = [{"requested_ids": list(range(N)), "finished": time.time(), "failures": []}]
        (ds / "manifest.json").write_text(json.dumps(m))
        return 0
    coll["make"]("registry", run_cmd=double).run()
    with pytest.raises(h7.StopInvocation):
        h7.collection_status("registry", coll["root"], coll["data"]["registry"])


def test_ra_ctrl_c_is_forwarded_and_waited_for(monkeypatch):
    events = []
    class FakeProc:
        def __init__(self, *a, **k):
            events.append(("start_new_session", k.get("start_new_session")))
            self.n = 0
        def wait(self):
            self.n += 1
            if self.n == 1:
                raise KeyboardInterrupt
            return 130
        def send_signal(self, sig):
            events.append(("signal", sig))
    monkeypatch.setattr(h7.subprocess, "Popen", FakeProc)
    import signal as _signal
    assert h7.run_collector(["x"]) == 130
    assert ("start_new_session", True) in events and ("signal", _signal.SIGINT) in events


def test_rf_absent_amendment_stops_everything(runs, monkeypatch, tmp_path):
    monkeypatch.setattr(h7, "AMENDMENT", tmp_path / "missing.md")
    ds, ex = runs["data"]["registry"]
    with pytest.raises(h7.EnvironmentMismatch):
        h7.build_design("A", "registry", ds, ex)
    chat = FakeChat()
    with pytest.raises(h7.EnvironmentMismatch):
        runs["runner"]("A", "registry", chat).run()
    assert not chat.calls


def test_rd_empty_amendment_hash_file_is_mismatch(locked_amendment):
    h7.amendment_sha()                                    # valid amendment and hash file: accepted
    h7.AMENDMENT_SHA_FILE.write_text("")                  # same amendment, empty hash file
    with pytest.raises(h7.EnvironmentMismatch, match="missing or empty"):
        h7.amendment_sha()


def test_x1_stale_collect_lock_is_recorded_and_voids_the_domain(coll):
    def leaves_lock(argv):
        coll["collector"]("registry")(argv)
        (coll["data"]["registry"] / ".collect.lock").write_text("")     # lock left behind after the collector exits
        return 0
    coll["make"]("registry", run_cmd=leaves_lock).run()
    post = h6.read_json(coll["root"] / "collection_env" / "registry_1_post.json")
    assert post["collect_lock_present"] is True
    (coll["data"]["registry"] / ".collect.lock").unlink()                 # someone deletes the stale lock by hand
    calls = []
    with pytest.raises(h7.StopInvocation, match="void"):
        coll["make"]("registry", run_cmd=lambda a: calls.append(a) or 0).run()
    assert not calls
    with pytest.raises(h7.StopInvocation, match="void"):
        h7.collection_status("registry", coll["root"], coll["data"]["registry"])
