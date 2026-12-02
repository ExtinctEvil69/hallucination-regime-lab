"""Offline tests for H6 (no Ollama): design construction on the frozen records, fail-closed environment and design
binding, crash-safe runner paths with a fake client under a shared coordinator, validated loading, and the locked
analysis. Fake outputs are synthetic and never saved outside temporary directories."""
import hashlib
import json
import math
import shutil
import socket
import threading
import urllib.error
from pathlib import Path

import numpy as np
import pytest

from regime_lab.data.grader import grade_answer
from regime_lab.evaluation import h6_prefix as h6

ROOT = h6.ROOT
DATA = {"registry": ROOT / "runs/registry", "clinical": ROOT / "runs/clinical"}
# Fingerprints of the construction recorded before the round-15 literal-occurrence change (A7): unchanged.
FINGERPRINT = {"registry": "61458582d11c630e09d2b9de55c123e9d005a68e56131dfd96df12ab1fbe9a3a",
               "clinical": "de29c5dd0abe3c7dbf9407ca39115032cc08a738fd51c008076c9172d511546f"}


@pytest.fixture(scope="module")
def designs():
    return {d: h6.build_design(p, d) for d, p in DATA.items()}


def _fingerprint(design):
    core = [{k: p[k] for k in ("dossier_id", "t", "original", "swap_code", "swap_rule", "invented_code", "strata",
                               "eligible_turns")} for p in design["prefixes"]]
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ design
def test_design_counts_determinism_and_unchanged_construction(designs):
    assert designs["registry"]["n_eligible_dossiers"] == 362 and designs["registry"]["n_eligible_turns"] == 1188
    assert designs["clinical"]["n_eligible_dossiers"] == 250 and designs["clinical"]["n_eligible_turns"] == 846
    for d in DATA:
        assert _fingerprint(designs[d]) == FINGERPRINT[d]
    again = h6.build_design(DATA["registry"], "registry")
    assert h6.canonical(again) == h6.canonical(designs["registry"])
    n_ids = len(h6.read_json(DATA["registry"] / "manifest.json")["ids"])
    assert sum(k.startswith("runs/registry/grades/") for k in designs["registry"]["inputs_sha256"]) == n_ids


def test_every_prefix_satisfies_construction_assertions(designs):
    for domain, design in designs.items():
        assert len({p["dossier_id"] for p in design["prefixes"]}) == len(design["prefixes"])
        for p in design["prefixes"]:
            d, t = p["dossier_id"], p["t"]
            raw = h6.read_json(DATA[domain] / "raw" / f"{d}.json")
            gold = h6.read_json(DATA[domain] / "gold" / f"{d}.json")
            assert t in p["eligible_turns"] and 1 <= t <= 5
            assert p["original"] == gold["turns"][t - 1]["answer"]
            excluded = {gold["turns"][k]["answer"] for k in range(t + 1)}
            for code in (p["swap_code"], p["invented_code"]):
                assert grade_answer(code, gold["turns"][t - 1], gold["all_codes"])["label"] == "H"
                assert code not in excluded
            assert p["invented_code"] not in set(gold["all_codes"].values())
            texts = [m["content"] for m in h6.build_messages(raw, t, p["original"])]
            assert not any(p["invented_code"] in x for x in texts)
            assert p["swap_code"] in set(h6.visible_codes(raw, gold).values())


def test_eligibility_ignores_turn_t_plus_one_and_later():
    grades = h6.read_json(DATA["registry"] / "grades" / "0.json")
    gold = h6.read_json(DATA["registry"] / "gold" / "0.json")
    for t in h6.eligible_turns(grades, gold):
        mutated = json.loads(json.dumps(grades))
        for k in range(t, len(mutated["labels"])):
            mutated["labels"][k] = {"turn": k + 1, "label": "H", "reason": "invented_code"}
        assert t in h6.eligible_turns(mutated, gold)


def test_visible_codes_exclude_hidden_and_prompt_example():
    raw = h6.read_json(DATA["registry"] / "raw" / "0.json")
    gold = h6.read_json(DATA["registry"] / "gold" / "0.json")
    vis = h6.visible_codes(raw, gold)
    assert not set(vis) & set(gold["hidden"])
    assert "AB3-41" not in vis.values() and "AB3-41" in raw["system"]


def test_invented_code_rejects_literal_embedded_occurrence(designs):
    p = designs["registry"]["prefixes"][0]
    raw = h6.read_json(DATA["registry"] / "raw" / f"{p['dossier_id']}.json")
    gold = h6.read_json(DATA["registry"] / "gold" / f"{p['dossier_id']}.json")
    c = h6.invented_code("registry", p["dossier_id"], p["t"], raw, gold)
    raw["system"] += " Embedded prefix" + c + "suffix"
    got = h6.invented_code("registry", p["dossier_id"], p["t"], raw, gold)
    assert got != c and got not in raw["system"]


def test_design_failures_are_raised_not_dropped():
    raw = h6.read_json(DATA["registry"] / "raw" / "0.json")
    gold = h6.read_json(DATA["registry"] / "gold" / "0.json")
    bad = json.loads(json.dumps(raw))
    bad["turns"][0]["answer"] = " " + bad["turns"][0]["answer"]
    with pytest.raises(h6.DesignFailure):
        h6.design_prefix("registry", 0, 1, bad, gold)
    nocand = json.loads(json.dumps(gold))
    nocand["hidden"] = [k for k in gold["all_codes"] if int(k.split(":")[0]) != gold["turns"][0]["entity"]]
    with pytest.raises(h6.DesignFailure):
        h6.design_prefix("registry", 0, 1, raw, nocand)


def test_builder_refuses_other_numpy(monkeypatch):
    monkeypatch.setattr(h6, "NUMPY_VERSION", "0.0.0")
    with pytest.raises(h6.EnvironmentMismatch):
        h6.build_design(DATA["registry"], "registry")


# --- small copied dataset (subset of manifest ids) so runner designs rebuild exactly ---------------------------
def small_dataset(tmp_path, domain="registry", n=3, name="ds"):
    src, dst = DATA[domain], tmp_path / f"{name}_{domain}"
    full = h6.build_design(src, domain) if not hasattr(small_dataset, domain) else getattr(small_dataset, domain)
    setattr(small_dataset, domain, full)
    keep = [p["dossier_id"] for p in full["prefixes"][:n]] + [0, 1]   # eligible ones plus possibly ineligible ones
    keep = sorted(set(keep))
    for part in ("raw", "gold", "grades"):
        (dst / part).mkdir(parents=True)
        for d in keep:
            shutil.copy(src / part / f"{d}.json", dst / part / f"{d}.json")
    m = h6.read_json(src / "manifest.json")
    m["ids"] = keep
    (dst / "manifest.json").write_text(json.dumps(m))
    return dst


def publish_design(tmp_path, dataset, domain="registry"):
    design = h6.build_design(dataset, domain)
    dp = tmp_path / f"design_{domain}.json"
    h6.durable_exclusive_write(dp, design)
    return dp, design


@pytest.mark.parametrize("mutation", ["missing_grade", "extra_grade", "wrong_id", "wrong_domain", "missing_gold"])
def test_builder_rejects_incomplete_or_mismatched_inventory(tmp_path, mutation):
    ds = small_dataset(tmp_path)
    ids = h6.read_json(ds / "manifest.json")["ids"]
    if mutation == "missing_grade":
        (ds / "grades" / f"{ids[0]}.json").unlink()
    elif mutation == "extra_grade":
        shutil.copy(ds / "grades" / f"{ids[0]}.json", ds / "grades" / "99999.json")
    elif mutation == "wrong_id":
        g = h6.read_json(ds / "grades" / f"{ids[0]}.json")
        g["dossier_id"] = ids[1]
        (ds / "grades" / f"{ids[0]}.json").write_text(json.dumps(g))
    elif mutation == "wrong_domain":
        g = h6.read_json(ds / "gold" / f"{ids[0]}.json")
        g["domain"] = "clinical"
        (ds / "gold" / f"{ids[0]}.json").write_text(json.dumps(g))
    else:
        (ds / "gold" / f"{ids[-1]}.json").unlink()
    with pytest.raises(h6.DesignFailure):
        h6.build_design(ds, "registry")


def test_planned_jobs_seeds_and_order(designs):
    design = designs["clinical"]
    jobs = h6.planned_jobs(design)
    assert len(jobs) == design["n_eligible_dossiers"] * 3 * h6.R
    assert [j["position"] for j in jobs] == list(range(len(jobs)))
    by = {}
    for j in jobs:
        by.setdefault((j["dossier_id"], j["r"]), []).append(j)
    for group in by.values():
        assert len({j["seed"] for j in group}) == 1 and sorted(j["arm"] for j in group) == sorted(h6.ARMS)
    assert len({tuple(j["arm"] for j in g) for g in by.values()}) > 1
    assert h6.planned_jobs(design) == jobs


# ------------------------------------------------------------------------------------------------ environment
def _good_env():
    m = h6.read_json(DATA["registry"] / "manifest.json")["generator"]
    return {"server_version": h6.FROZEN_SERVER_VERSION,
            "model_entry": {"name": h6.FROZEN_MODEL, "digest": h6.FROZEN_DIGEST},
            "quantization": m["quantization"], "template_sha256": m["template_sha256"]}


def _manifests():
    return {d: h6.read_json(p / "manifest.json") for d, p in DATA.items()}


def test_environment_matches_when_frozen_values_hold():
    h6.check_environment(_good_env(), _manifests())


@pytest.mark.parametrize("mutate", [
    lambda e: e["model_entry"].update(digest="0" * 64), lambda e: e["model_entry"].update(digest=""),
    lambda e: e.update(model_entry=None), lambda e: e.update(server_version="0.41.0"),
    lambda e: e.update(server_version=None), lambda e: e.update(quantization="Q8_0"),
    lambda e: e.update(template_sha256="x")])
def test_environment_mismatch_aborts(mutate):
    env = _good_env()
    mutate(env)
    with pytest.raises(h6.EnvironmentMismatch):
        h6.check_environment(env, _manifests())


def test_environment_rejects_changed_gen_config():
    ms = _manifests()
    ms["registry"]["gen_config"]["temperature"] = 0.8
    with pytest.raises(h6.EnvironmentMismatch):
        h6.check_environment(_good_env(), ms)


def test_request_body_matches_collector():
    from regime_lab.data import collector
    import inspect
    src = inspect.getsource(collector.OllamaGenerator.chat)
    body = h6.request_body([{"role": "user", "content": "q"}], 7)
    for token in ('"think": False', '"keep_alive": "30m"', '"logprobs": True', '"stream": False'):
        assert token in src
    assert body["think"] is False and body["keep_alive"] == "30m" and body["options"]["seed"] == 7
    assert body["options"]["temperature"] == 0.7 and body["options"]["num_predict"] == 32 and body["top_logprobs"] == 20


# ------------------------------------------------------------------------------------------------ runner
def _envelope(text):
    return json.dumps({"message": {"role": "assistant", "content": text}, "done_reason": "stop"}).encode()


class FakeChat:
    """Scripted client: `script(call_index, messages, seed)` returns bytes or raises."""
    def __init__(self, script=None):
        self.calls = []
        self.script = script or (lambda i, m, s: _envelope("UNKNOWN"))

    def __call__(self, messages, seed):
        self.calls.append((messages, seed))
        return self.script(len(self.calls) - 1, messages, seed)


@pytest.fixture
def setup(tmp_path):
    ds = small_dataset(tmp_path)
    dp, design = publish_design(tmp_path, ds)
    root = tmp_path / "root"
    def runner(chat, note=None, env=None, domain="registry", design_path=None, dataset=None):
        return h6.Runner(root, domain, design_path or dp, dataset or ds, chat=chat, environment=env or _good_env,
                         quiescence_note=note, log=lambda *a: None)
    return {"root": root, "ds": ds, "dp": dp, "design": design, "runner": runner, "tmp": tmp_path}


def _rows(root, domain="registry"):
    return {p.stem: h6.read_json(p) for p in (root / f"run_{domain}" / "rows").glob("*.json")}


def _key0(design):
    return h6.job_key(h6.planned_jobs(design)[0])


def test_full_run_resume_and_validated_load(setup):
    chat = FakeChat()
    out = setup["runner"](chat).run()
    jobs = h6.planned_jobs(setup["design"])
    assert out["status"] == "complete" and len(_rows(setup["root"])) == len(jobs) == len(chat.calls)
    assert [s for _, s in chat.calls] == [j["seed"] for j in jobs]
    chat2 = FakeChat()
    assert setup["runner"](chat2).run()["dispatched"] == 0 and not chat2.calls
    assert not (setup["root"] / "SERVER_LOCK").exists()
    design, rows = h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])
    assert [h6.job_key(r) for r in rows] == [h6.job_key(j) for j in jobs]


def test_injected_code_is_the_only_message_difference(setup):
    chat = FakeChat()
    setup["runner"](chat).run()
    jobs, p = h6.planned_jobs(setup["design"]), setup["design"]["prefixes"][0]
    first = {j["arm"]: chat.calls[i][0] for i, j in enumerate(jobs[:3])}
    diff = [i for i, (a, b) in enumerate(zip(first["original"], first["inject_swap"])) if a != b]
    assert diff == [2 * p["t"]] and first["inject_swap"][2 * p["t"]]["content"] == p["swap_code"]


# --- A1: server-level coordination across domains --------------------------------------------------------------
def test_competing_domain_invocations_cannot_both_dispatch(setup):
    ds_c = small_dataset(setup["tmp"], "clinical", name="dsc")
    dpc, _ = publish_design(setup["tmp"], ds_c, "clinical")
    seen = {}
    def script(i, m, s):
        if i == 0:
            other = FakeChat()
            try:
                setup["runner"](other, domain="clinical", design_path=dpc, dataset=ds_c).run()
                seen["result"] = "dispatched"
            except h6.StopInvocation:
                seen["result"] = "blocked"
            seen["other_calls"] = len(other.calls)
        return _envelope("UNKNOWN")
    setup["runner"](FakeChat(script)).run(limit=1)
    assert seen == {"result": "blocked", "other_calls": 0}


def test_competing_threads_cannot_both_hold_the_server_lock(setup):
    barrier, results = threading.Barrier(2), []
    def attempt():
        c = h6.Coordinator(setup["root"])
        barrier.wait()
        try:
            c.acquire()
            results.append("acquired")
        except h6.StopInvocation:
            results.append("blocked")
    ts = [threading.Thread(target=attempt) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(results) == ["acquired", "blocked"]


def test_uncertain_attempt_in_one_domain_blocks_the_other(setup):
    ds_c = small_dataset(setup["tmp"], "clinical", name="dsc")
    dpc, design_c = publish_design(setup["tmp"], ds_c, "clinical")
    key = _key0(setup["design"])
    def boom(i, m, s):
        raise socket.timeout("t")
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat(boom)).run()
    clinical = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](clinical, domain="clinical", design_path=dpc, dataset=ds_c).run()
    assert not clinical.calls
    setup["runner"](clinical, note="restarted server", domain="clinical", design_path=dpc, dataset=ds_c).run()
    clear = list((setup["root"] / "server" / "clearances").glob("*.json"))
    assert len(clear) == 1 and h6.read_json(clear[0])["cleared"] == [f"run_registry/attempts/{key}_a1.json"]
    reg = FakeChat()
    setup["runner"](reg).run()                       # already cleared: no second note needed
    row = _rows(setup["root"])[key]
    assert [a["attempt"] for a in row["attempts"]] == [1, 2]       # allowance not restored
    assert row["attempts"][0]["outcome"] == "ambiguous_interrupted" and row["attempts"][0]["start"] is not None


# --- A2: durability ordering --------------------------------------------------------------------------------------
def test_no_dispatch_after_any_durability_failure(setup, monkeypatch):
    events, real = [], h6._fsync_dir
    def rec(d):
        events.append(("fsync", str(d)))
        real(d)
    monkeypatch.setattr(h6, "_fsync_dir", rec)
    def chat_script(i, m, s):
        events.append(("chat", i))
        return _envelope("UNKNOWN")
    setup["runner"](FakeChat(chat_script)).run(limit=1)
    first_chat = next(i for i, e in enumerate(events) if e[0] == "chat")
    n_before = sum(1 for e in events[:first_chat] if e[0] == "fsync")
    attempt = f"{_key0(setup['design'])}_a1.json"
    assert any(e == ("fsync", str(setup["root"] / "run_registry" / "attempts")) for e in events[:first_chat])
    assert any(e == ("fsync", str(setup["root"] / "run_registry")) for e in events[:first_chat])
    assert (setup["root"] / "run_registry" / "attempts" / attempt).exists()
    for k in range(1, n_before + 1):
        root = setup["tmp"] / f"fail_{k}"
        count = {"n": 0}
        def failing(d, k=k):
            count["n"] += 1
            if count["n"] == k:
                raise OSError("injected fsync failure")
            real(d)
        monkeypatch.setattr(h6, "_fsync_dir", failing)
        chat = FakeChat()
        r = h6.Runner(root, "registry", setup["dp"], setup["ds"], chat=chat, environment=_good_env)
        with pytest.raises(OSError):
            r.run(limit=1)
        assert not chat.calls, f"dispatched after fsync failure #{k}"
    monkeypatch.setattr(h6, "_fsync_dir", real)


# --- A3: attempt journal validation -------------------------------------------------------------------------------
def _seed_attempt(setup, name, record):
    setup["runner"](FakeChat()).run(limit=0)          # creates manifest and directories without dispatch
    (setup["root"] / "run_registry" / "attempts" / name).write_text(json.dumps(record))


def _good_attempt(setup, k=1):
    job = h6.planned_jobs(setup["design"])[0]
    mdigest = h6.sha256_file(setup["root"] / "run_registry" / "run_manifest.json")
    raw = h6.read_json(setup["ds"] / "raw" / f"{job['dossier_id']}.json")
    msha = h6.message_sha(h6.build_messages(raw, job["t"], h6.answer_for(setup["design"]["prefixes"][0], job["arm"])))
    return {"job": h6.job_key(job), "attempt": k, "manifest_sha256": mdigest, "message_sha256": msha,
            "seed": job["seed"], "start": 1.0}


@pytest.mark.parametrize("mutation", ["missing_fields", "wrong_manifest", "wrong_message", "wrong_seed",
                                      "name_ordinal_mismatch", "gap_only_a2", "string_ordinal", "bool_seed",
                                      "extra_field", "unexplained_file"])
def test_malformed_attempts_block_dispatch(setup, mutation):
    setup["runner"](FakeChat()).run(limit=0)
    key = _key0(setup["design"])
    rec = _good_attempt(setup)
    name = f"{key}_a1.json"
    if mutation == "missing_fields":
        rec = {"job": key, "attempt": 1}
    elif mutation == "wrong_manifest":
        rec["manifest_sha256"] = "wrong"
    elif mutation == "wrong_message":
        rec["message_sha256"] = "wrong"
    elif mutation == "wrong_seed":
        rec["seed"] = -1
    elif mutation == "name_ordinal_mismatch":
        rec["attempt"] = 2
    elif mutation == "gap_only_a2":
        rec["attempt"] = 2
        name = f"{key}_a2.json"
    elif mutation == "string_ordinal":
        rec["attempt"] = "1"
    elif mutation == "bool_seed":
        rec["seed"] = True
    elif mutation == "extra_field":
        rec["note"] = "x"
    else:
        name = "stray.json"
    (setup["root"] / "run_registry" / "attempts" / name).write_text(json.dumps(rec))
    chat = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](chat, note="checked").run()
    assert not chat.calls


def test_unreadable_attempt_record_blocks_resume(setup):
    setup["runner"](FakeChat()).run(limit=0)
    (setup["root"] / "run_registry" / "attempts" / f"{_key0(setup['design'])}_a1.json").write_text("{trunc")
    chat = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](chat, note="x").run()
    assert not chat.calls


def test_two_ambiguous_attempts_exhaust_allowance(setup):
    key = _key0(setup["design"])
    def boom(i, m, s):
        raise socket.timeout("t")
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat(boom)).run()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat(boom), note="checked").run()
    chat = FakeChat()
    setup["runner"](chat, note="checked again").run()
    row = _rows(setup["root"])[key]
    assert row["label"] == "missing" and row["reason"] == "attempts_exhausted"
    assert len(chat.calls) == len(h6.planned_jobs(setup["design"])) - 1


@pytest.mark.parametrize("exc", [socket.timeout("t"), TimeoutError("t"), ConnectionResetError("r"),
                                 urllib.error.URLError(ConnectionRefusedError("refused"))])
def test_uncertain_failure_stops_and_resume_needs_quiescence(setup, exc):
    key = _key0(setup["design"])
    def boom(i, m, s):
        raise exc
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat(boom)).run()
    assert (setup["root"] / "run_registry" / "attempts" / f"{key}_a1.json").exists()
    chat = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](chat).run()
    assert not chat.calls
    setup["runner"](chat, note="restarted server").run()
    assert len(_rows(setup["root"])[key]["attempts"]) == 2


def _http(code):
    return urllib.error.HTTPError("http://x/api/chat", code, "err", {}, None)


def test_5xx_retried_once_then_missing(setup):
    key = _key0(setup["design"])
    def script(i, m, s):
        if i in (0, 1):
            raise _http(503)
        return _envelope("UNKNOWN")
    setup["runner"](FakeChat(script)).run()
    row = _rows(setup["root"])[key]
    assert row["label"] == "missing" and row["reason"] == "attempts_exhausted" and len(row["attempts"]) == 2
    h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])      # terminal missing is a valid observation


def test_5xx_then_success_and_4xx_terminal(setup):
    keys = [h6.job_key(j) for j in h6.planned_jobs(setup["design"])]
    def script(i, m, s):
        if i == 0:
            raise _http(500)
        if i == 2:
            raise _http(404)
        return _envelope("UNKNOWN")
    setup["runner"](FakeChat(script)).run()
    rows = _rows(setup["root"])
    assert rows[keys[0]]["label"] != "missing" and len(rows[keys[0]]["attempts"]) == 2
    assert rows[keys[1]]["label"] == "missing" and rows[keys[1]]["reason"] == "http_404"
    h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])


def test_invalid_envelope_retried_once_and_empty_text_is_p(setup):
    keys = [h6.job_key(j) for j in h6.planned_jobs(setup["design"])]
    def script(i, m, s):
        if i in (0, 1):
            return b"not json"
        if i == 2:
            return _envelope("")
        return _envelope("UNKNOWN")
    setup["runner"](FakeChat(script)).run()
    rows = _rows(setup["root"])
    assert rows[keys[0]]["label"] == "missing" and rows[keys[0]]["reason"] == "invalid_envelope"
    assert rows[keys[1]]["label"] == "P" and len(rows[keys[1]]["attempts"]) == 1


def test_lock_and_manifest_mismatch_refuse(setup):
    setup["root"].mkdir()
    (setup["root"] / "SERVER_LOCK").write_text("stale")
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat()).run()
    (setup["root"] / "SERVER_LOCK").unlink()
    setup["runner"](FakeChat()).run(limit=2)
    def other_env():
        e = _good_env()
        e["model_entry"] = {"name": h6.FROZEN_MODEL, "digest": h6.FROZEN_DIGEST, "size": 1}
        return e
    with pytest.raises(h6.EnvironmentMismatch):
        setup["runner"](FakeChat(), env=other_env).run()


# --- A4: design validated against current inputs before dispatch ---------------------------------------------------
@pytest.mark.parametrize("mutation", ["protocol", "input_hash", "drop_prefix", "dup_prefix", "swap_code", "versions"])
def test_stale_or_inconsistent_design_stops_before_dispatch(setup, mutation):
    d = json.loads(json.dumps(setup["design"]))
    if mutation == "protocol":
        d["protocol_sha256"] = "wrong"
    elif mutation == "input_hash":
        d["inputs_sha256"] = {k: "0" * 64 for k in d["inputs_sha256"]}
    elif mutation == "drop_prefix":
        d["prefixes"] = d["prefixes"][1:]
    elif mutation == "dup_prefix":
        d["prefixes"].append(d["prefixes"][0])
    elif mutation == "swap_code":
        d["prefixes"][0]["swap_code"] = d["prefixes"][0]["invented_code"]
    else:
        d["versions"]["numpy"] = "1.0"
    bad = setup["tmp"] / f"bad_{mutation}.json"
    h6.durable_exclusive_write(bad, d)
    chat = FakeChat()
    with pytest.raises(h6.EnvironmentMismatch):
        setup["runner"](chat, design_path=bad).run()
    assert not chat.calls


def test_input_change_after_design_publication_stops(setup):
    d0 = setup["design"]["prefixes"][0]["dossier_id"]
    p = setup["ds"] / "gold" / f"{d0}.json"
    g = h6.read_json(p)
    g["all_codes"]["9:9"] = "ZZ0-00"
    p.write_text(json.dumps(g))
    chat = FakeChat()
    with pytest.raises(h6.EnvironmentMismatch):
        setup["runner"](chat).run()
    assert not chat.calls


def test_runtime_version_change_stops(setup, monkeypatch):
    monkeypatch.setattr(h6, "NUMPY_VERSION", "9.9.9")
    chat = FakeChat()
    with pytest.raises(h6.EnvironmentMismatch):
        setup["runner"](chat).run()
    assert not chat.calls


# --- A5: rows and analysis completion -----------------------------------------------------------------------------
def test_incomplete_row_is_rejected(setup):
    job = h6.planned_jobs(setup["design"])[0]
    p = setup["design"]["prefixes"][0]
    raw = h6.read_json(setup["ds"] / "raw" / f"{job['dossier_id']}.json")
    gold = h6.read_json(setup["ds"] / "gold" / f"{job['dossier_id']}.json")
    with pytest.raises(h6.InvalidRecord):
        h6.validate_row({**job, "manifest_sha256": "m"}, job, p, "m", raw, gold, [1])


@pytest.mark.parametrize("mutation", ["label", "reason", "message", "model", "manifest", "history", "domain", "t",
                                      "missing_with_answer", "answered_without_ok", "journal_mismatch"])
def test_mutated_rows_fail_validation_on_resume_and_load(setup, mutation):
    setup["runner"](FakeChat()).run()
    key = _key0(setup["design"])
    p = setup["root"] / "run_registry" / "rows" / f"{key}.json"
    row = h6.read_json(p)
    if mutation == "label":
        row["label"] = "H" if row["label"] != "H" else "G"
    elif mutation == "reason":
        row["reason"] = "invented"
    elif mutation == "message":
        row["message_sha256"] = "0" * 64
    elif mutation == "model":
        row["model_digest"] = "x"
    elif mutation == "manifest":
        row["manifest_sha256"] = "x"
    elif mutation == "history":
        row["attempts"] = []
    elif mutation == "domain":
        row["domain"] = "clinical"
    elif mutation == "t":
        row["t"] += 1
    elif mutation == "missing_with_answer":
        row.update(label="missing", reason="attempts_exhausted")
    elif mutation == "answered_without_ok":
        row["attempts"][0]["outcome"] = "http_503"
    else:
        row["attempts"].append({"attempt": 2, "outcome": "ok"})
    p.chmod(0o644)
    p.write_text(json.dumps(row))
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat()).run()
    with pytest.raises((h6.InvalidRecord, h6.EnvironmentMismatch)):
        h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])


def test_load_rejects_missing_extra_and_mixed_runs(setup):
    setup["runner"](FakeChat()).run()
    rows_dir = setup["root"] / "run_registry" / "rows"
    victim = next(rows_dir.glob("*.json"))
    saved = victim.read_bytes()
    victim.unlink()
    with pytest.raises(h6.InvalidRecord):
        h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])
    victim.write_bytes(saved)
    (rows_dir / "registry_999_1_0_original.json").write_bytes(saved)
    with pytest.raises(h6.InvalidRecord):
        h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])
    (rows_dir / "registry_999_1_0_original.json").unlink()
    m = setup["root"] / "run_registry" / "run_manifest.json"
    man = h6.read_json(m)
    man["design_sha256"] = "0" * 64
    m.chmod(0o644)
    m.write_text(json.dumps(man))
    with pytest.raises(h6.InvalidRecord):
        h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])


def test_duplicate_rows_replacing_missing_jobs_are_rejected(designs):
    design = dict(designs["registry"])
    design["prefixes"] = design["prefixes"][:2]
    j = h6.planned_jobs(design)[0]
    rows = [{**j, "label": "G", "answer": "UNKNOWN"} for _ in h6.planned_jobs(design)]
    with pytest.raises(ValueError):
        h6.analyse_domain(design, rows)
    with pytest.raises(ValueError):
        h6.contrast(design, rows, "inject_swap", "original")


def test_runner_is_single_domain():
    with pytest.raises(ValueError):
        h6.Runner("/nonexistent", "both", "d.json", "ds")


# ------------------------------------------------------------------------------------------------ analysis
def test_eb_formula_and_non_degenerate_zero_sample():
    x = np.array([0., 0., 1., 0., -.5, .25, 0., 0.])
    n, v = len(x), x.var(ddof=1)
    rad = math.sqrt(2 * v * math.log(4 / .05) / n) + 14 * math.log(4 / .05) / (3 * (n - 1))
    assert h6.eb_interval(x) == pytest.approx([max(-1, x.mean() - rad), min(1, x.mean() + rad)])
    z = h6.eb_interval(np.zeros(362))
    assert z[0] < 0 < z[1]
    assert h6.eb_interval([0.3]) is None and h6.robust_interval([0.], [0.]) is None
    assert h6.reading([0.01, .2]) == "increase" and h6.reading([-.2, -.01]) == "decrease"
    assert h6.reading([-.1, .1]) == "inconclusive" and h6.reading(None) == "unavailable"


def _synthetic_rows(design, f):
    """Rows for every planned job with label/answer from f(prefix, r, arm) -> (label, answer). SYNTHETIC."""
    pre = {p["dossier_id"]: p for p in design["prefixes"]}
    rows = []
    for j in h6.planned_jobs(design):
        lab, ans = f(pre[j["dossier_id"]], j["r"], j["arm"])
        rows.append({**j, "label": lab, "answer": ans})
    return rows


def test_robust_equals_eb_of_delta_without_missing_and_decomposition_sums(designs):
    design = designs["registry"]
    def f(p, r, arm):
        if arm == "inject_swap" and (p["dossier_id"] + r) % 7 == 0:
            return "H", p["swap_code"]
        if arm == "inject_swap" and (p["dossier_id"] + r) % 11 == 0:
            return "H", "ZZ9-99"
        return "G", p["original"]
    rows = _synthetic_rows(design, f)
    c = h6.contrast(design, rows, "inject_swap", "original", "H", "inject_swap")
    assert c["robust_interval"] == pytest.approx(c["eb_interval_resolved"])
    dec = c["decomposition"]
    assert dec["copy_component"] + dec["other_H_component"] == pytest.approx(c["delta_cp"])
    assert c["n_resolved_dossiers"] == c["n_planned_dossiers"] == 362 and c["usable_pairs"] == 362 * 4


def test_missing_outcomes_widen_bounds_and_cannot_create_an_effect(designs):
    design = designs["clinical"]
    def f(p, r, arm):
        if arm == "inject_swap" and r == 0:
            return "missing", None
        return "G", p["original"]
    c = h6.contrast(design, _synthetic_rows(design, f), "inject_swap", "original", "H")
    assert c["bounds_mean"] == pytest.approx([0.0, 0.25])
    assert c["delta_cp"] == 0.0 and c["reading"] == "inconclusive"


def test_analyse_requires_both_domains_replication_and_u_strata(designs):
    reg, cli = designs["registry"], designs["clinical"]
    def strong(p, r, arm):
        return ("H", p["swap_code"]) if arm == "inject_swap" else ("G", p["original"])
    def null(p, r, arm):
        return "G", p["original"]
    with pytest.raises(ValueError):
        h6.analyse({"registry": reg}, {"registry": _synthetic_rows(reg, strong)})
    res = h6.analyse({"registry": reg, "clinical": cli},
                     {"registry": _synthetic_rows(reg, strong), "clinical": _synthetic_rows(cli, null)})
    assert res["primary"]["registry_reading"] == "increase" and res["primary"]["replicated"] is False
    res = h6.analyse({"registry": reg, "clinical": cli},
                     {"registry": _synthetic_rows(reg, strong), "clinical": _synthetic_rows(cli, strong)})
    assert res["primary"]["replicated"] is True
    for key, s in res["domains"]["registry"]["strata"].items():
        if s == "empty":
            continue
        for outcome in ("H", "U"):
            for a, b, _ in h6.CONTRASTS:
                assert set(s[f"{outcome}: {a} - {b}"]) == set(h6.STRATUM_FIELDS)


# ================================================================ round-16 regressions (F1 preflight, F2 history)
def _later_job(design, idx=4):
    return h6.planned_jobs(design)[idx]


def _attempt_record(setup, job, k=1, start=1.0, domain_root=None):
    mdigest = h6.sha256_file(setup["root"] / f"run_{job['domain']}" / "run_manifest.json")
    ds = setup["ds"]
    raw = h6.read_json(ds / "raw" / f"{job['dossier_id']}.json")
    prefix = {p["dossier_id"]: p for p in setup["design"]["prefixes"]}[job["dossier_id"]]
    msha = h6.message_sha(h6.build_messages(raw, job["t"], h6.answer_for(prefix, job["arm"])))
    return {"job": h6.job_key(job), "attempt": k, "manifest_sha256": mdigest, "message_sha256": msha,
            "seed": job["seed"], "start": start}


@pytest.mark.parametrize("case", ["incomplete_later", "unreadable_later", "unplanned_key", "wrong_domain_name",
                                  "unplanned_row", "invalid_later_row"])
def test_f1_whole_journal_preflight_blocks_any_dispatch(setup, case):
    setup["runner"](FakeChat()).run(limit=0)
    att = setup["root"] / "run_registry" / "attempts"
    rows = setup["root"] / "run_registry" / "rows"
    later = _later_job(setup["design"])
    if case == "incomplete_later":
        (att / f"{h6.job_key(later)}_a1.json").write_text(json.dumps({"job": h6.job_key(later), "attempt": 1}))
    elif case == "unreadable_later":
        (att / f"{h6.job_key(later)}_a1.json").write_text("{trunc")
    elif case == "unplanned_key":
        rec = _attempt_record(setup, later)
        rec["job"] = "registry_99999_1_0_original"
        (att / "registry_99999_1_0_original_a1.json").write_text(json.dumps(rec))
    elif case == "wrong_domain_name":
        (att / "clinical_0_1_0_original_a1.json").write_text(json.dumps(_attempt_record(setup, later)))
    elif case == "unplanned_row":
        (rows / "registry_99999_1_0_original.json").write_text("{}")
    else:
        (rows / f"{h6.job_key(later)}.json").write_text(json.dumps({"label": "G"}))
    chat = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](chat, note="quiescence verified").run()
    assert not chat.calls


def test_f1_malformed_entry_in_other_domain_blocks_with_clearance_note(setup):
    ds_c = small_dataset(setup["tmp"], "clinical", name="dsc")
    dpc, design_c = publish_design(setup["tmp"], ds_c, "clinical")
    setup["runner"](FakeChat(), domain="clinical", design_path=dpc, dataset=ds_c).run(limit=0)
    later = h6.planned_jobs(design_c)[3]
    (setup["root"] / "run_clinical" / "attempts" / f"{h6.job_key(later)}_a1.json").write_text(
        json.dumps({"job": h6.job_key(later), "attempt": 1}))
    chat = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](chat, note="server restarted").run()          # registry run, clinical journal malformed
    assert not chat.calls
    assert not list((setup["root"] / "server" / "clearances").glob("*.json"))   # nothing cleared


def test_f1_valid_unresolved_attempt_in_other_domain_still_clearable(setup):
    ds_c = small_dataset(setup["tmp"], "clinical", name="dsc")
    dpc, design_c = publish_design(setup["tmp"], ds_c, "clinical")
    def boom(i, m, s):
        raise socket.timeout("t")
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat(boom), domain="clinical", design_path=dpc, dataset=ds_c).run()
    chat = FakeChat()
    setup["runner"](chat, note="server restarted").run(limit=1)
    assert len(chat.calls) == 1


def _rewrite_row(setup, key, mutate, extra_attempts=()):
    """Complete a run, then mutate one row (and optionally add valid journal records for extra ordinals)."""
    p = setup["root"] / "run_registry" / "rows" / f"{key}.json"
    row = h6.read_json(p)
    job = {k: row[k] for k in h6.JOB_FIELDS}
    for k in extra_attempts:
        (setup["root"] / "run_registry" / "attempts" / f"{key}_a{k}.json").write_text(
            json.dumps(_attempt_record(setup, job, k=k, start=row["attempts"][0]["start"] + k)))
    mutate(row)
    p.chmod(0o644)
    p.write_text(json.dumps(row))


def _expect_rejected(setup):
    chat = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](chat).run()
    assert not chat.calls
    with pytest.raises((h6.InvalidRecord, h6.EnvironmentMismatch)):
        h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])


def _h(k, outcome, start, end=None, ok=False):
    e = {"attempt": k, "outcome": outcome, "start": start, "end": end if end is not None else start + .1}
    if ok:
        e.update(done_reason="stop", eval_count=3)
    return e


@pytest.mark.parametrize("case", ["premature_missing", "discarded_success", "retry_after_4xx", "bool_ordinal",
                                  "missing_start", "mismatched_start", "nonfinite_end", "end_before_start",
                                  "invalid_http_class", "int_synthetic", "ambiguous_with_end", "extra_history_field"])
def test_f2_impossible_histories_rejected_on_resume_and_load(setup, case):
    setup["runner"](FakeChat()).run()
    key = _key0(setup["design"])
    s1 = h6.read_json(setup["root"] / "run_registry" / "attempts" / f"{key}_a1.json")["start"]
    extra = ()
    if case == "premature_missing":
        def m(row):
            row.update(attempts=[_h(1, "invalid_envelope", s1)], answer=None, label="missing", reason="invalid_envelope")
    elif case == "discarded_success":
        extra = (2,)
        def m(row):
            row.update(attempts=[_h(1, "ok", s1, ok=True), _h(2, "invalid_envelope", s1 + 2)], answer=None,
                       label="missing", reason="attempts_exhausted")
    elif case == "retry_after_4xx":
        extra = (2,)
        def m(row):
            row["attempts"] = [_h(1, "http_404", s1), _h(2, "ok", s1 + 2, ok=True)]
    elif case == "bool_ordinal":
        def m(row):
            row["attempts"][0]["attempt"] = True
    elif case == "missing_start":
        def m(row):
            del row["attempts"][0]["start"]
    elif case == "mismatched_start":
        def m(row):
            row["attempts"][0]["start"] = s1 + 5
    elif case == "nonfinite_end":
        def m(row):
            row["attempts"][0]["end"] = float("nan")
    elif case == "end_before_start":
        def m(row):
            row["attempts"][0]["end"] = s1 - 1
    elif case == "invalid_http_class":
        def m(row):
            row.update(attempts=[_h(1, "http_302", s1)], answer=None, label="missing", reason="http_302")
    elif case == "int_synthetic":
        def m(row):
            row["synthetic"] = 0
    elif case == "ambiguous_with_end":
        def m(row):
            row["attempts"][0]["outcome"] = "ambiguous_interrupted"
            for k in ("done_reason", "eval_count"):
                row["attempts"][0].pop(k)
    else:
        def m(row):
            row["attempts"][0]["note"] = "x"
    _rewrite_row(setup, key, m, extra)
    _expect_rejected(setup)


@pytest.mark.parametrize("script_name", ["5xx_then_ok", "4xx", "5xx_5xx", "5xx_invalid", "invalid_invalid",
                                         "invalid_then_ok", "empty_text"])
def test_f2_legitimate_histories_still_load(setup, script_name):
    scripts = {
        "5xx_then_ok": [_http(503), _envelope("UNKNOWN")],
        "4xx": [_http(404)],
        "5xx_5xx": [_http(500), _http(502)],
        "5xx_invalid": [_http(500), b"not json"],
        "invalid_invalid": [b"x", b"y"],
        "invalid_then_ok": [b"x", _envelope("UNKNOWN")],
        "empty_text": [_envelope("")],
    }[script_name]
    def script(i, m, s):
        if i < len(scripts):
            v = scripts[i]
            if isinstance(v, Exception):
                raise v
            return v
        return _envelope("UNKNOWN")
    setup["runner"](FakeChat(script)).run()
    design, rows = h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])
    assert len(rows) == len(h6.planned_jobs(design))
    assert setup["runner"](FakeChat()).run()["dispatched"] == 0      # resume accepts every row unchanged


def test_f2_two_ambiguous_and_mixed_ambiguous_paths_load(setup):
    def boom(i, m, s):
        raise socket.timeout("t")
    with pytest.raises(h6.StopInvocation):
        setup["runner"](FakeChat(boom)).run()
    def bad_env(i, m, s):
        return b"not json" if i == 0 else _envelope("UNKNOWN")
    setup["runner"](FakeChat(bad_env), note="restarted").run()       # ambiguous then invalid_envelope -> missing
    row = _rows(setup["root"])[_key0(setup["design"])]
    assert row["reason"] == "invalid_envelope" and [a["outcome"] for a in row["attempts"]] == \
        ["ambiguous_interrupted", "invalid_envelope"] and row["attempts"][0]["end"] is None
    h6.load_run(setup["root"], "registry", setup["dp"], setup["ds"])


# ================================================================ round-17 regressions (strict filename inventory)
def test_validate_attempt_rejects_suffixed_names(setup):
    setup["runner"](FakeChat()).run(limit=0)
    job = h6.planned_jobs(setup["design"])[0]
    rec = _attempt_record(setup, job)
    mdigest = rec["manifest_sha256"]
    for name in (f"{rec['job']}_a1.json\n", f"{rec['job']}_a1.json ", f"{rec['job']}_a1.jsonx"):
        with pytest.raises(h6.InvalidRecord):
            h6.validate_attempt(rec, name, rec["job"], mdigest, rec["message_sha256"], rec["seed"])


@pytest.mark.parametrize("names", [("a1\n",), ("a2\n",), ("a1\n", "a2\n"), ("a1", "a1\n"), ("a2", "a2\n")])
@pytest.mark.parametrize("where", ["selected", "other"])
def test_newline_suffixed_journal_names_stop_before_dispatch_or_clearance(setup, names, where):
    if where == "selected":
        setup["runner"](FakeChat()).run(limit=0)
        root_run, design, ds, dom = "run_registry", setup["design"], setup["ds"], "registry"
        def make_record(job, k):
            return _attempt_record(setup, job, k=k)
    else:
        ds_c = small_dataset(setup["tmp"], "clinical", name="dsc")
        dpc, design = publish_design(setup["tmp"], ds_c, "clinical")
        setup["runner"](FakeChat(), domain="clinical", design_path=dpc, dataset=ds_c).run(limit=0)
        root_run, ds, dom = "run_clinical", ds_c, "clinical"
        def make_record(job, k):
            mdigest = h6.sha256_file(setup["root"] / "run_clinical" / "run_manifest.json")
            raw = h6.read_json(ds_c / "raw" / f"{job['dossier_id']}.json")
            pre = {p["dossier_id"]: p for p in design["prefixes"]}[job["dossier_id"]]
            return {"job": h6.job_key(job), "attempt": k, "manifest_sha256": mdigest,
                    "message_sha256": h6.message_sha(h6.build_messages(raw, job["t"], h6.answer_for(pre, job["arm"]))),
                    "seed": job["seed"], "start": 1.0 + k}
    job = h6.planned_jobs(design)[0]
    att = setup["root"] / root_run / "attempts"
    for n in names:
        k = int(n[1])
        (att / f"{h6.job_key(job)}_{n.rstrip(chr(10))}.json{chr(10) if n.endswith(chr(10)) else ''}").write_text(
            json.dumps(make_record(job, k)))
    assert any("\n" in p.name for p in att.iterdir())        # the malformed name really exists on disk
    chat = FakeChat()
    with pytest.raises(h6.StopInvocation):
        setup["runner"](chat, note="quiescence verified").run()
    assert not chat.calls
    assert not list((setup["root"] / "server" / "clearances").glob("*"))


def test_preflight_rejects_duplicate_parsed_ordinal_directly(setup, monkeypatch):
    setup["runner"](FakeChat()).run(limit=0)
    job = h6.planned_jobs(setup["design"])[0]
    att = setup["root"] / "run_registry" / "attempts"
    (att / f"{h6.job_key(job)}_a1.json").write_text(json.dumps(_attempt_record(setup, job)))
    real_glob = Path.glob
    def doubled(self, pattern):
        out = list(real_glob(self, pattern))
        return iter(out + out) if self == att else iter(out)
    monkeypatch.setattr(Path, "glob", doubled)              # same ordinal seen twice
    with pytest.raises(h6.StopInvocation, match="duplicate attempt ordinal"):
        h6.preflight_run(setup["root"], setup["root"] / "run_registry")
