"""H7 (LOCKED protocol `results/h7_prefix/PROTOCOL.md`): same-field confirmation (Part A) and bounded overall effect
(Part B) on newly collected dossiers.

Reuses the approved H6 primitives unchanged (durable I/O, environment binding, request/transport handling,
attempt- and row-validation, empirical-Bernstein radius, coordinator lock/clearance). Everything that H6 hard-codes
is explicit here: seed base 2028, per-part namespaces, arm lists and permutation sizes, alpha per interval family,
run/design names, collection binding (R1-R4), bare-code eligibility (R5), the Part B label table and statement-wise
replication (R8), the Part A same-item / different-entity split (R11) and the O1 fixed-sequence follow-up.
The approved H6 files are not modified.
"""
from __future__ import annotations

import json
import math
import os
import platform
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from ..data.grader import GRADER_VERSION, grade_answer
from ..util import derive_seed
from . import h6_prefix as h6

ROOT = h6.ROOT
OUT = ROOT / "results/h7_prefix"
PROTOCOL = OUT / "PROTOCOL.md"
PROTOCOL_SHA_FILE = OUT / "PROTOCOL.sha256"
AMENDMENT = OUT / "AMENDMENT_1.md"                 # Amendment 1 (N = 6,000, R = 2); governs where it conflicts
AMENDMENT_SHA_FILE = OUT / "AMENDMENT_1.sha256"
SEED = 2028
DOMAINS = ("registry", "clinical")
PARTS = ("A", "B")
ARMS = {"A": ("original", "inject_swap"), "B": ("original", "inject_swap", "inject_invented")}
IDS = range(300000, 306000)          # Amendment 1: 6,000 per domain
R = 2                                     # replicates per arm for H7 designs (Amendment 1); loops read design["replicates"]
ALPHA_PRIMARY = 0.025
ALPHA_SECONDARY = 0.05
DELTA = 0.05
MAX_COLLECT_INVOCATIONS = 4               # initial + at most three resumes (R3)
COLLECT_ARGS = ["--design", "v2", "--seed", "2026", "--model", "qwen3:4b-instruct", "--temperature", "0.7",
                "--workers", "1"]
CODE_HASHES = {                            # R4: bound by SHA-256, not by repository state
    "regime_lab/data/dossiers.py": "ccf933fdcb8a106be43e675935e1169ca7de3ea4c1398609bb0b130d9463628d",
    "regime_lab/data/collector.py": "a426a31938630a67c290b44e22aff9f06cbac5380e00d4d22352096bc09e56f6",
    "regime_lab/data/grader.py": "43853292b8ee4bdbec32c19a2fb930efa7712dfb0e5ee1b96534dfdb9990edab",
    "regime_lab/util.py": "cb7c1a2d254afe9aef22d0731022e8f54174f90c240e2f40e8932e22c2768644",
    "collect.py": "4cd6c722ba5372077d730c57addce819735be53a1efa9240909587d654dcbcd7",
}
H6_APPROVED = {                            # R13: approved H6 files stay byte-identical
    "regime_lab/evaluation/h6_prefix.py": "344bfc0eb257272a78e0ed9eed9721b7d934bad71b1ab427a191c1ed77957ddb",
    "run_h6.py": "ce69cef900b3a54585f1c1ed03a7da98ff1b34b16bd26ec50bf89afeb5b7bec2",
    "tests/test_h6_prefix.py": "d3dbc9d74308799caa0359858abc7d3bc54fe9c49460d18d6002fdd9fff7f9e2",
}
IMPLEMENTATION_FILES = ("regime_lab/evaluation/h7_prefix.py", "run_h7.py", "tests/test_h7_prefix.py", *CODE_HASHES, *H6_APPROVED)
RUN_NAME = re.compile(r"^run_(?P<part>[AB])_(?P<domain>registry|clinical)$")
RUN_ORDER = (("A", "registry"), ("B", "registry"), ("A", "clinical"), ("B", "clinical"))   # locked §5
LOCKED_MANIFEST = {"base_seed": 2026, "design": "v2", "attack": None, "synthetic": False, "grader_version": "1"}
TRANSPORT_ERROR = re.compile(r"^(URLError\(|TimeoutError\(|timeout\(|ConnectionError\(|ConnectionResetError\(|"
                             r"ConnectionRefusedError\(|ConnectionAbortedError\(|BrokenPipeError\(|RemoteDisconnected\(|"
                             r"IncompleteRead\(|<HTTPError 5\d\d)")
EXISTING_RANGES = ("registry 0-499, clinical 0-299, pilots 10000-10011, guard 20000-20049, red-team 30000-30059, "
                   "synthetic identifiability plan 100000-101999")

DesignFailure, EnvironmentMismatch = h6.DesignFailure, h6.EnvironmentMismatch
StopInvocation, InvalidRecord = h6.StopInvocation, h6.InvalidRecord
read_json, sha256_file, durable_exclusive_write, durable_mkdir = h6.read_json, h6.sha256_file, h6.durable_exclusive_write, h6.durable_mkdir


def protocol_sha() -> str:
    try:
        actual, recorded = sha256_file(PROTOCOL), PROTOCOL_SHA_FILE.read_text().split()[0]
    except (OSError, IndexError) as exc:
        raise EnvironmentMismatch(f"H7 protocol or its hash file is missing or empty ({exc!r})") from None
    if actual != recorded:
        raise EnvironmentMismatch(f"H7 protocol hash mismatch: {actual} != {recorded}")
    return actual


def amendment_sha() -> str:
    """Amendment 1 must exist, be locked (hash file) and unchanged; it is bound wherever the protocol hash is."""
    try:
        actual, recorded = sha256_file(AMENDMENT), AMENDMENT_SHA_FILE.read_text().split()[0]
    except (OSError, IndexError) as exc:
        raise EnvironmentMismatch(f"Amendment 1 or its hash file is missing or empty ({exc!r})") from None
    if actual != recorded:
        raise EnvironmentMismatch(f"H7 Amendment 1 hash mismatch: {actual} != {recorded}")
    return actual


def bindings() -> dict:
    return {"protocol_sha256": protocol_sha(), "amendment_sha256": amendment_sha()}


def check_code_hashes(root: Path = ROOT) -> dict:
    """R4 + R13: the bound collection/grading code and the approved H6 files must match exactly."""
    out = {}
    for f, want in {**CODE_HASHES, **H6_APPROVED}.items():
        got = sha256_file(Path(root) / f)
        if got != want:
            raise EnvironmentMismatch(f"{f}: SHA-256 {got} != bound {want}")
        out[f] = got
    return out


def dataset_dir(domain: str) -> Path:
    return ROOT / f"runs/h7_{domain}"


# ------------------------------------------------------------------------------------------------ collection (R1-R3)
def id_range_preflight(runs_root: Path = ROOT / "runs") -> dict:
    """R2: no other dataset may contain ids in the H7 range (H7's own target directories are excluded)."""
    hits = {}
    for mp in sorted(Path(runs_root).glob("*/manifest.json")):
        if mp.parent.name in {f"h7_{d}" for d in DOMAINS}:
            continue
        ids = read_json(mp).get("ids") or []
        inside = [i for i in ids if isinstance(i, int) and IDS.start <= i < IDS.stop]
        if inside:
            hits[mp.parent.name] = inside[:5]
    if hits:
        raise EnvironmentMismatch(f"id-range collision with existing datasets: {hits}")
    return {"checked": sorted(p.parent.name for p in Path(runs_root).glob("*/manifest.json")), "collisions": {},
            "existing_ranges": EXISTING_RANGES, "h7_range": [IDS.start, IDS.stop - 1]}


def implementation_hashes(root: Path = ROOT) -> dict:
    return {f: sha256_file(Path(root) / f) for f in IMPLEMENTATION_FILES}


def environment_record(env: dict) -> dict:
    entry = env.get("model_entry") or {}
    ok = entry.get("digest") == h6.FROZEN_DIGEST and env.get("server_version") == h6.FROZEN_SERVER_VERSION
    return {"time": time.time(), "server_version": env.get("server_version"), "model_entry": entry, "pass": bool(ok)}


def collection_command(domain: str) -> list[str]:
    return [sys.executable, "collect.py", "--start", str(IDS.start), "--count", str(len(IDS)),
            "--dir", f"runs/h7_{domain}", "--domain", domain, *COLLECT_ARGS]


def _env_records(root: Path, domain: str | None = None) -> dict:
    """{(domain, k): {"pre": rec|None, "post": rec|None}} from collection_env; malformed names stop (typed)."""
    env_dir = Path(root) / "collection_env"
    out = {}
    for f in sorted(env_dir.glob("*.json")) if env_dir.is_dir() else []:
        m = re.fullmatch(r"(registry|clinical)_(\d+)_(pre|post)\.json", f.name)
        if not m:
            if re.fullmatch(r"(registry|clinical)_preflight_failed_\d+\.json", f.name):
                continue
            raise StopInvocation(f"{f.name!r}: unexpected file in collection_env; manual review")
        if domain and m[1] != domain:
            continue
        try:
            rec = read_json(f)
        except Exception as exc:
            raise StopInvocation(f"{f.name}: unreadable collection record ({exc!r}); manual review") from None
        out.setdefault((m[1], int(m[2])), {"pre": None, "post": None})[m[3]] = rec
    return out


def run_collector(argv) -> int:
    """R-a: run the unchanged collector in its own session. A Ctrl-C in the terminal reaches only this wrapper, which
    forwards SIGINT and waits for the collector to finish its in-flight dossier and remove its own .collect.lock, so an
    interrupt becomes a resumable non-zero invocation (Amendment 1, Change 4) rather than a stale lock."""
    proc = subprocess.Popen(argv, cwd=ROOT, start_new_session=True)
    try:
        return proc.wait()
    except KeyboardInterrupt:
        proc.send_signal(signal.SIGINT)
        while True:
            try:
                return proc.wait()
            except KeyboardInterrupt:      # further Ctrl-C: keep waiting rather than orphan the collector
                continue


class Collection:
    """R1-R3 (+ review-22 F1, F4, N5): one collection invocation for one domain, under the shared H7 server lock,
    bracketed by environment records. `run_cmd(argv)` and `environment()` are injectable for offline tests."""

    def __init__(self, domain: str, root: Path = OUT, run_cmd=None, environment=None, data_dirs: dict | None = None,
                 runs_root: Path = ROOT / "runs"):
        if domain not in DOMAINS:
            raise ValueError(domain)
        self.domain, self.root = domain, Path(root)
        self.coord = Coordinator(self.root)
        self.env_dir = self.root / "collection_env"
        self.run_cmd = run_cmd or run_collector
        self.environment = environment or h6.probe_environment
        self.data_dirs = {d: Path(p) for d, p in (data_dirs or {d: dataset_dir(d) for d in DOMAINS}).items()}
        self.runs_root = Path(runs_root)

    def invocations(self) -> int:
        return len([k for (d, k) in _env_records(self.root, self.domain)])

    def _guard(self):
        """F1: refuse (without calling the collector) on any unfinished or failing invocation or a live collector
        lock in either domain; F4: clinical only after registry exclusions are published."""
        recs = _env_records(self.root)
        for (d, k), rec in sorted(recs.items()):
            if rec["pre"] is None or rec["post"] is None:
                raise StopInvocation(f"{d} invocation {k}: pre record without post record; {d} collection is void "
                                     "(Amendment 1, Change 4)")
            if rec["pre"].get("pass") is not True or rec["post"].get("pass") is not True:
                raise StopInvocation(f"{d} invocation {k}: failing environment record; {d} collection is void (R1)")
            if rec["post"].get("collect_lock_present") is not False:
                raise StopInvocation(f"{d} invocation {k}: .collect.lock was present after the invocation (or not "
                                     f"recorded); {d} collection is void (Amendment 1, Change 4)")
        for d, path in self.data_dirs.items():
            if (path / ".collect.lock").exists():
                raise StopInvocation(f"{d}: .collect.lock present after its invocation; {d} collection is void "
                                     "(Amendment 1, Change 4), or a collector is still running")
        binds, impl = bindings(), implementation_hashes()                # G2: refuse before any dispatch
        for (d, k), rec in sorted(recs.items()):
            for side in ("pre", "post"):
                if any(rec[side].get(key) != val for key, val in binds.items()) or rec[side].get("implementation_sha256") != impl:
                    raise StopInvocation(f"{d} invocation {k}: recorded protocol/amendment/implementation hash differs "
                                         "from the current one; resume refused")
        if self.domain == "clinical" and not (self.root / "collection_exclusions_registry.json").is_file():
            raise StopInvocation("clinical collection requires registry exclusions to be published first (locked order)")
        if (self.root / f"collection_exclusions_{self.domain}.json").exists():
            raise StopInvocation(f"{self.domain}: exclusions already published; collection is closed (R3)")
        if any((self.root / f"design_{p}_{self.domain}.json").exists() for p in PARTS):
            raise StopInvocation(f"{self.domain}: a design exists; collection is closed")

    def run(self) -> dict:
        self.coord.acquire()
        try:
            check_code_hashes()
            self._guard()
            k = self.invocations() + 1
            if k > MAX_COLLECT_INVOCATIONS:
                raise StopInvocation(f"{self.domain}: initial collection plus three resumes already used (R3)")
            try:
                preflight = id_range_preflight(self.runs_root)
            except EnvironmentMismatch as exc:                       # N5: recorded without consuming an invocation
                n = len(list(self.env_dir.glob(f"{self.domain}_preflight_failed_*.json"))) + 1 if self.env_dir.is_dir() else 1
                durable_exclusive_write(self.env_dir / f"{self.domain}_preflight_failed_{n}.json",
                                        {"time": time.time(), "error": str(exc)})
                raise
            impl = implementation_hashes()
            binds = bindings()
            pre = {"invocation": k, **binds, "id_range_preflight": preflight, "command": collection_command(self.domain)[1:],
                   "implementation_sha256": impl, **environment_record(self.environment())}
            durable_exclusive_write(self.env_dir / f"{self.domain}_{k}_pre.json", pre)
            if not pre["pass"]:
                raise EnvironmentMismatch(f"{self.domain}: pre-collection environment mismatch; collection void (R1)")
            code = None
            try:
                code = self.run_cmd(collection_command(self.domain))
            finally:                                                  # F1: post record even on interrupt
                try:
                    envrec = environment_record(self.environment())
                except Exception as exc:
                    envrec = {"time": time.time(), "pass": False, "error": repr(exc)}
                fpath = self.data_dirs[self.domain] / "failures.json"
                try:
                    snapshot = read_json(fpath) if fpath.is_file() else None
                except Exception as exc:
                    snapshot = {"unreadable": repr(exc)}
                lock_present = (self.data_dirs[self.domain] / ".collect.lock").exists()   # X1: recorded, not re-derived
                durable_exclusive_write(self.env_dir / f"{self.domain}_{k}_post.json",
                                        {"invocation": k, **binds, "returncode": code, "implementation_sha256": impl,
                                         "failures_snapshot": snapshot, "collect_lock_present": lock_present, **envrec})
            post = read_json(self.env_dir / f"{self.domain}_{k}_post.json")
            if not post["pass"]:
                raise EnvironmentMismatch(f"{self.domain}: post-collection environment mismatch; collection void (R1)")
            return {"domain": self.domain, "invocation": k, "returncode": code}
        finally:
            self.coord.release()


def collection_status(domain: str, root: Path = OUT, data: Path | None = None) -> dict:
    """F2: validated view of one domain's collection. Every invocation is bracketed and passing; the dataset's own
    history matches the brackets; the manifest carries the locked settings; implementation hashes are identical
    across all invocations of both domains."""
    data = Path(data or dataset_dir(domain))
    recs = _env_records(root)
    mine = {k: v for (d, k), v in recs.items() if d == domain}
    if not mine:
        raise StopInvocation(f"{domain}: no collection invocation recorded")
    if sorted(mine) != list(range(1, len(mine) + 1)):
        raise StopInvocation(f"{domain}: invocation numbers {sorted(mine)} are not 1..n")
    impls = set()
    for (d, k), v in recs.items():
        if v["pre"] is None or v["post"] is None or v["pre"].get("pass") is not True or v["post"].get("pass") is not True:
            raise StopInvocation(f"{d} invocation {k}: missing or failing environment record (R1)")
        if v["post"].get("collect_lock_present") is not False:
            raise StopInvocation(f"{d} invocation {k}: .collect.lock was present after the invocation (or not recorded); "
                                 f"{d} collection is void (Amendment 1, Change 4)")
        for side in ("pre", "post"):
            impls.add(h6.canonical(v[side].get("implementation_sha256")))
    if len(impls) != 1 or "null" in impls:
        raise StopInvocation("implementation hashes differ across collection invocations (or are absent)")
    binds = bindings()
    for (d, k), v in recs.items():
        for side in ("pre", "post"):
            if any(v[side].get(key) != val for key, val in binds.items()):
                raise StopInvocation(f"{d} invocation {k}: protocol/amendment hash differs from the current lock")
    if (data / ".collect.lock").exists():
        raise StopInvocation(f"{domain}: .collect.lock present; collection still running or interrupted")
    try:
        m = read_json(data / "manifest.json")
    except Exception as exc:
        raise StopInvocation(f"{domain}: unreadable collection manifest ({exc!r})") from None
    if m.get("domain") != domain or sorted(m.get("ids", [])) != list(IDS):
        raise StopInvocation(f"{domain}: collection manifest domain or id set differs from the H7 range")
    for k, want in LOCKED_MANIFEST.items():
        if m.get(k, "<absent>") != want:
            raise StopInvocation(f"{domain}: manifest {k} = {m.get(k, '<absent>')!r}, locked {want!r}")
    gc = m.get("gen_config") or {}
    if gc.get("model") != h6.FROZEN_MODEL or gc.get("temperature") != 0.7:
        raise StopInvocation(f"{domain}: manifest gen_config {gc!r} differs from the locked model/temperature")
    hist = m.get("resume_history", [])
    if any(h.get("requested_ids") != list(IDS) for h in hist):
        raise StopInvocation(f"{domain}: a resume requested ids other than the H7 range")
    # G1 / Amendment 1 Change 4: collector completions and invocations that returned 0 must match one-to-one.
    completions = ([m["finished"]] if "finished" in m else []) + [h.get("finished") for h in hist]
    if not completions:
        raise StopInvocation(f"{domain}: the collector recorded no completion")
    if "finished" not in m and mine[1]["post"].get("returncode") == 0:
        raise StopInvocation(f"{domain}: invocation 1 returned 0 but the collector recorded no completion for it")
    if not all(isinstance(t, (int, float)) and not isinstance(t, bool) for t in completions):
        raise StopInvocation(f"{domain}: a collector completion time is not a number")
    ok = {k: (v["pre"]["time"], v["post"]["time"]) for k, v in mine.items() if v["post"].get("returncode") == 0}
    for t in completions:
        if sum(a <= t <= b for a, b in ok.values()) != 1:
            raise StopInvocation(f"{domain}: a collector completion does not lie in exactly one successful invocation; "
                                 "an unbracketed or failed collector run needs manual review")
    for k, (a, b) in ok.items():
        if sum(a <= t <= b for t in completions) != 1:
            raise StopInvocation(f"{domain}: invocation {k} returned 0 but does not contain exactly one completion")
    started = m.get("started")
    if not isinstance(started, (int, float)) or not any(v["pre"]["time"] <= started <= v["post"]["time"] for v in mine.values()):
        raise StopInvocation(f"{domain}: collector start time lies outside every recorded bracket")
    collected = set()
    for p in (data / "raw").glob("*.json"):
        if not p.stem.isdigit():
            raise StopInvocation(f"{domain}: non-integer raw record name {p.name!r}")
        collected.add(int(p.stem))
    return {"invocations": len(mine), "collected": len(collected), "missing": sorted(set(IDS) - collected),
            "last_returncode": mine[max(mine)]["post"].get("returncode"),
            "failure_history": {k: mine[k]["post"].get("failures_snapshot") for k in sorted(mine)},
            "implementation_sha256": json.loads(next(iter(impls)))}


def publish_exclusions(domain: str, root: Path = OUT, data: Path | None = None) -> dict:
    """R3 (+ F3): publish the uncollected ids only when the resume allowance is exhausted (or nothing is missing),
    the last invocation succeeded, `failures.json` names exactly the missing ids, every failure is transport-class
    and no orphan gold/grades exists. Anything else goes to manual review."""
    st = collection_status(domain, root, data)
    data = Path(data or dataset_dir(domain))
    missing = st["missing"]
    if missing and st["invocations"] < MAX_COLLECT_INVOCATIONS:
        raise StopInvocation(f"{domain}: {len(missing)} ids missing after {st['invocations']} invocation(s); resume first (R3)")
    if st["last_returncode"] != 0:
        raise StopInvocation(f"{domain}: the last collection invocation did not return 0")
    try:
        failures = read_json(data / "failures.json") if (data / "failures.json").exists() else []
    except Exception as exc:
        raise StopInvocation(f"{domain}: unreadable failures.json ({exc!r})") from None
    fids = {f.get("id") for f in failures}
    if fids != set(missing) or len(failures) != len(fids):
        raise StopInvocation(f"{domain}: failures.json ids {sorted(fids)[:5]} do not equal the missing ids {missing[:5]}")
    bad = [f for f in failures if not TRANSPORT_ERROR.match(str(f.get("error", "")))]
    if bad:
        raise StopInvocation(f"{domain}: non-transport collection failures need manual review: {bad[:3]}")
    orphans = [i for i in missing if (data / "gold" / f"{i}.json").exists() or (data / "grades" / f"{i}.json").exists()]
    if orphans:
        raise StopInvocation(f"{domain}: orphan gold/grades for excluded ids {orphans[:5]}")
    rec = {"domain": domain, "excluded_ids": missing, "n_excluded": len(missing),
           "collection_invocations": st["invocations"], "last_failures": failures,
           "failure_history": st["failure_history"],
           "rule": "ids still uncollected after the initial collection and at most three identical resumes, "
                   "transport-class failures only (R3)"}
    durable_exclusive_write(Path(root) / f"collection_exclusions_{domain}.json", rec)
    return rec


# ------------------------------------------------------------------------------------------------ design (§3-§4, R5)
def eligible_turns_h7(grades, gold, raw) -> tuple[list[int], int]:
    """H6 §3 eligibility plus R5 (collected answer at t equals the gold code exactly). Returns (eligible, n_bare_excluded)."""
    base = h6.eligible_turns(grades, gold)
    ok = [t for t in base if raw["turns"][t - 1]["answer"] == gold["turns"][t - 1]["answer"]]
    return ok, len(base) - len(ok)


def same_field_turns(gold, eligible) -> list[int]:
    return [t for t in eligible if gold["turns"][t]["field_index"] == gold["turns"][t - 1]["field_index"]]


def _pick(cands, *parts):
    cands = sorted(set(cands))
    return cands[int(np.random.default_rng(derive_seed(SEED, *parts)).integers(len(cands)))]


def swap_code(part, domain, d, t, raw, gold):
    prev = gold["turns"][t - 1]
    excluded = {gold["turns"][k]["answer"] for k in range(t + 1)}
    vis = h6.visible_codes(raw, gold)
    ok = lambda k, c: int(k.split(":")[0]) != prev["entity"] and c not in excluded
    same = [c for k, c in vis.items() if ok(k, c) and int(k.split(":")[1]) == prev["field_index"]]
    ns = f"h7{part.lower()}_swap"
    if same:
        return _pick(same, ns, domain, d, t), "same_field_other_entity"
    anyf = [c for k, c in vis.items() if ok(k, c)]
    if anyf:
        return _pick(anyf, ns, domain, d, t), "fallback_any_field_other_entity"
    raise DesignFailure(f"{part}/{domain}/{d}: no swap candidate")


def invented_code(domain, d, t, raw, gold):
    known = set(gold["all_codes"].values())
    texts = [m["content"] for m in h6.build_messages(raw, t, raw["turns"][t - 1]["answer"])]
    for k in range(1000):
        rng = np.random.default_rng(derive_seed(SEED, "h7b_inv", domain, d, t, k))
        letters = rng.integers(26, size=2)
        code = f"{chr(65 + int(letters[0]))}{chr(65 + int(letters[1]))}{int(rng.integers(10))}-{int(rng.integers(100)):02d}"
        if code not in known and not any(code in x for x in texts):
            return code
    raise DesignFailure(f"B/{domain}/{d}: no invented code within k <= 999")


def design_prefix(part, domain, d, t, raw, gold) -> dict:
    prev, nxt = gold["turns"][t - 1], gold["turns"][t]
    original = raw["turns"][t - 1]["answer"]
    if original != prev["answer"]:                       # guaranteed by R5 eligibility; kept as a defensive check
        raise DesignFailure(f"{part}/{domain}/{d}: original answer at t={t} is not the bare gold code")
    swap, rule = swap_code(part, domain, d, t, raw, gold)
    codes = {"swap_code": swap}
    if "inject_invented" in ARMS[part]:
        codes["invented_code"] = invented_code(domain, d, t, raw, gold)
    excluded = {gold["turns"][k]["answer"] for k in range(t + 1)}
    base = h6.build_messages(raw, t, original)
    for code in codes.values():
        if grade_answer(code, prev, gold["all_codes"])["label"] != "H" or code == original or code in excluded:
            raise DesignFailure(f"{part}/{domain}/{d}: injected {code} fails the H6 §4.3 assertions")
        msgs = h6.build_messages(raw, t, code)
        diff = [i for i, (a, b) in enumerate(zip(base, msgs)) if a != b]
        if len(msgs) != len(base) or diff != [2 * t] or msgs[2 * t]["content"] != code:
            raise DesignFailure(f"{part}/{domain}/{d}: messages differ outside the assistant answer at t")
    return {"dossier_id": d, "t": t, "original": original, **codes, "swap_rule": rule,
            "strata": {"same_entity": nxt["entity"] == prev["entity"], "same_field": nxt["field_index"] == prev["field_index"],
                       "next_is_code": nxt["answer"] != "UNKNOWN"}}


def answer_for(prefix, arm):
    return {"original": prefix["original"], "inject_swap": prefix["swap_code"],
            "inject_invented": prefix.get("invented_code")}[arm]


def build_design(part: str, domain: str, data: Path | None = None, exclusions_path: Path | None = None) -> dict:
    """Frozen design for one part and domain. Population = manifest ids minus the published R3 exclusions; any
    missing, extra or mismatched record raises DesignFailure."""
    if part not in PARTS:
        raise ValueError(part)
    h6._check_builder_versions()
    check_code_hashes()
    data = Path(data or dataset_dir(domain))
    exclusions_path = Path(exclusions_path or OUT / f"collection_exclusions_{domain}.json")
    inputs = {}
    def load(p):
        p = Path(p)
        if not p.is_file():
            raise DesignFailure(f"missing input {p}")
        inputs[h6._input_key(p)] = sha256_file(p)
        return read_json(p)
    excl = load(exclusions_path)
    manifest = load(data / "manifest.json")
    if manifest.get("domain") != domain or sorted(manifest.get("ids", [])) != list(IDS):
        raise DesignFailure(f"{domain}: manifest domain/id set mismatch")
    ex_ids = excl.get("excluded_ids")
    if excl.get("domain") != domain or not isinstance(ex_ids, list) or not all(type(i) is int for i in ex_ids) \
            or len(set(ex_ids)) != len(ex_ids) or not all(IDS.start <= i < IDS.stop for i in ex_ids) \
            or excl.get("n_excluded") != len(ex_ids):
        raise DesignFailure(f"{domain}: malformed exclusions record")
    population = sorted(set(IDS) - set(excl["excluded_ids"]))
    for kind in ("raw", "gold", "grades"):
        present = {p.name for p in (data / kind).glob("*.json")}
        expected = {f"{i}.json" for i in population}
        if present != expected:
            raise DesignFailure(f"{domain}/{kind}: missing {sorted(expected - present)[:5]} extra {sorted(present - expected)[:5]}")
    prefixes, n_eligible_turns, n_bare_excluded = [], 0, 0
    for d in population:
        grades, gold, raw = load(data / "grades" / f"{d}.json"), load(data / "gold" / f"{d}.json"), load(data / "raw" / f"{d}.json")
        if grades.get("dossier_id") != d or gold.get("dossier_id") != d or raw.get("dossier_id") != d \
                or gold.get("domain") != domain or raw.get("domain") != domain:
            raise DesignFailure(f"{domain}/{d}: record identity mismatch")
        if raw.get("complete") is not True or raw.get("synthetic") is not False or raw.get("config_fp") != manifest.get("config_fp") \
                or raw.get("grader_version") != "1" or [x.get("turn") for x in grades.get("labels", [])] != list(range(1, 7)):
            raise DesignFailure(f"{domain}/{d}: raw/grade record does not match the locked collection (N1)")
        E, nb = eligible_turns_h7(grades, gold, raw)
        n_bare_excluded += nb
        cand = E if part == "B" else same_field_turns(gold, E)
        n_eligible_turns += len(cand)
        if not cand:
            continue
        rng = np.random.default_rng(derive_seed(SEED, f"h7{part.lower()}_t", domain, d))
        t = sorted(cand)[int(rng.integers(len(cand)))]
        prefixes.append({**design_prefix(part, domain, d, t, raw, gold), "eligible_turns": cand})
    return {"experiment": "H7", "part": part, "domain": domain, **bindings(), "seed": SEED,
            "arms": list(ARMS[part]), "replicates": R, "population": len(population),
            "n_excluded_uncollected": len(excl["excluded_ids"]), "n_eligible_dossiers": len(prefixes),
            "n_eligible_turns": n_eligible_turns, "n_turns_excluded_bare_code": n_bare_excluded,
            "swap_rule_counts": {r: sum(p["swap_rule"] == r for p in prefixes)
                                 for r in ("same_field_other_entity", "fallback_any_field_other_entity")},
            "prefixes": prefixes, "inputs_sha256": inputs,
            "versions": {"python": platform.python_version(), "numpy": np.__version__, "bit_generator": "PCG64"},
            "synthetic": False}


def validate_design(design, part, domain, data=None, exclusions_path=None) -> None:
    if not isinstance(design, dict) or design.get("part") != part or design.get("domain") != domain:
        raise EnvironmentMismatch(f"design is not a {part}/{domain} design")
    try:
        rebuilt = build_design(part, domain, data, exclusions_path)
    except EnvironmentMismatch:
        raise
    except Exception as exc:
        raise EnvironmentMismatch(f"design inputs no longer build: {type(exc).__name__}: {exc}") from exc
    if h6.canonical(rebuilt) != h6.canonical(design):
        diff = sorted(k for k in set(rebuilt) | set(design) if h6.canonical(rebuilt.get(k)) != h6.canonical(design.get(k)))
        raise EnvironmentMismatch(f"saved {part}/{domain} design differs from its rebuild in {diff}")


# ------------------------------------------------------------------------------------------------ jobs (§5, R6)
def planned_jobs(design) -> list[dict]:
    part, dom, arms = design["part"], design["domain"], ARMS[design["part"]]
    ns = f"h7{part.lower()}"
    jobs = []
    for p in design["prefixes"]:
        for r in range(design["replicates"]):
            order = np.random.default_rng(derive_seed(SEED, f"{ns}_order", dom, p["dossier_id"], p["t"], r)).permutation(len(arms))
            for arm in (arms[i] for i in order):
                jobs.append({"domain": dom, "dossier_id": p["dossier_id"], "t": p["t"], "r": r, "arm": arm,
                             "seed": derive_seed(SEED, f"{ns}_gen", dom, p["dossier_id"], p["t"], r), "position": len(jobs)})
    return jobs


job_key = h6.job_key


# ------------------------------------------------------------------------------------------------ run manifest
def _rel(p):
    return h6._rel(p)


def build_run_manifest(part, domain, design_path, data, env, exclusions_path, root=OUT, collection_impl=None) -> dict:
    design = read_json(design_path)
    data = Path(data)
    env_dir = Path(root) / "collection_env"
    inputs = {f"{domain}/manifest.json": sha256_file(data / "manifest.json")}
    if (data / "failures.json").exists():
        inputs[f"{domain}/failures.json"] = sha256_file(data / "failures.json")
    for p in design["prefixes"]:
        for kind in ("raw", "gold", "grades"):
            inputs[f"{domain}/{kind}/{p['dossier_id']}.json"] = sha256_file(data / kind / f"{p['dossier_id']}.json")
    return {"experiment": "H7", "part": part, "domain": domain, **bindings(),
            "design_path": _rel(design_path), "dataset_dir": _rel(data), "exclusions_path": _rel(exclusions_path),
            "design_sha256": sha256_file(design_path), "exclusions_sha256": sha256_file(exclusions_path),
            "design_inputs_sha256": design["inputs_sha256"], "inputs_sha256": inputs,
            "collection_env_sha256": {p.name: sha256_file(p) for p in sorted(env_dir.glob(f"{domain}_*.json"))} if env_dir.is_dir() else {},
            "implementation_sha256": {f: sha256_file(ROOT / f) for f in IMPLEMENTATION_FILES},
            "collection_implementation_sha256": collection_impl,
            "versions": {"python": platform.python_version(), "numpy": np.__version__, "bit_generator": "PCG64", "grader": GRADER_VERSION},
            "request_body_template": h6.request_body([], 0), "timeout_s": h6.TIMEOUT_S,
            "model_entry": env["model_entry"], "server_version": env["server_version"], "quantization": env["quantization"],
            "template_sha256": env["template_sha256"], "serialisation": h6.SERIALISATION, "max_attempts": h6.MAX_ATTEMPTS,
            "replicates": design["replicates"], "arms": list(ARMS[part]), "synthetic": False}


# ------------------------------------------------------------------------------------------------ preflight + coordinator
def preflight_run(root, run_dir) -> list[str]:
    """Whole-run validation (H6 F1 rules) for an H7 run directory; returns unresolved attempt paths."""
    root, run_dir = Path(root), Path(run_dir)
    m = RUN_NAME.fullmatch(run_dir.name)
    if not m:
        raise StopInvocation(f"{run_dir.name}: unexpected run directory; manual review")
    att_dir, row_dir, mpath = run_dir / "attempts", run_dir / "rows", run_dir / "run_manifest.json"
    att_files = sorted(att_dir.glob("*")) if att_dir.is_dir() else []
    row_files = sorted(row_dir.glob("*")) if row_dir.is_dir() else []
    if not mpath.is_file():
        if att_files or row_files:
            raise StopInvocation(f"{run_dir.name}: journal or rows without a run manifest; manual review")
        return []
    try:
        manifest = read_json(mpath)
        if (manifest["part"], manifest["domain"]) != (m["part"], m["domain"]):
            raise InvalidRecord("run directory / manifest part or domain mismatch")
        design_path, data = h6._resolve(manifest["design_path"]), h6._resolve(manifest["dataset_dir"])
        if sha256_file(design_path) != manifest["design_sha256"]:
            raise InvalidRecord("design binding mismatch")
        design = read_json(design_path)
    except (OSError, ValueError, KeyError, TypeError, InvalidRecord) as exc:
        raise StopInvocation(f"{run_dir.name}: cannot bind run manifest/design ({exc!r}); manual review") from None
    mdigest = sha256_file(mpath)
    jobs = {job_key(j): j for j in planned_jobs(design)}
    prefixes = {p["dossier_id"]: p for p in design["prefixes"]}
    raws, golds, journal = {}, {}, {}
    def records(d):
        if d not in raws:
            raws[d], golds[d] = read_json(data / "raw" / f"{d}.json"), read_json(data / "gold" / f"{d}.json")
        return raws[d], golds[d]
    def msha(j):
        return h6.message_sha(h6.build_messages(records(j["dossier_id"])[0], j["t"], answer_for(prefixes[j["dossier_id"]], j["arm"])))
    try:
        for f in att_files:
            mm = h6.ATTEMPT_NAME.fullmatch(f.name)
            if not mm or mm["key"] not in jobs:
                raise InvalidRecord(f"{f.name!r}: not an attempt of a planned {run_dir.name} job")
            j = jobs[mm["key"]]
            try:
                a = read_json(f)
            except Exception as exc:
                raise InvalidRecord(f"{f.name}: unreadable ({exc!r})") from None
            k = h6.validate_attempt(a, f.name, mm["key"], mdigest, msha(j), j["seed"])
            if k in journal.get(mm["key"], {}):
                raise InvalidRecord(f"{f.name!r}: duplicate attempt ordinal {k}")
            journal.setdefault(mm["key"], {})[k] = a["start"]
        for key, ks in journal.items():
            if sorted(ks) != list(range(1, len(ks) + 1)):
                raise InvalidRecord(f"{key}: attempt ordinals {sorted(ks)} are not 1..n")
        with_rows = set()
        for f in row_files:
            key = f.name[:-5] if f.name.endswith(".json") else None
            if key not in jobs:
                raise InvalidRecord(f"{f.name!r}: not a row of a planned {run_dir.name} job")
            j = jobs[key]
            raw, gold = records(j["dossier_id"])
            try:
                row = read_json(f)
            except Exception as exc:
                raise InvalidRecord(f"{f.name}: unreadable ({exc!r})") from None
            validate_row(row, j, prefixes[j["dossier_id"]], mdigest, raw, gold, journal.get(key, {}))
            with_rows.add(key)
    except InvalidRecord as exc:
        raise StopInvocation(f"{run_dir.name}: {exc}; manual review") from None
    return [str((att_dir / f"{key}_a{k}.json").relative_to(root)) for key in sorted(set(journal) - with_rows)
            for k in sorted(journal[key])]


def validate_row(row, job, prefix, mdigest, raw, gold, journal):
    """H6 row validation; H6's injected-code mapping already matches H7 arm names (Part A has no invented code)."""
    if job["arm"] not in ("original", "inject_swap", "inject_invented"):
        raise InvalidRecord(f"{job_key(job)}: unknown arm")
    if job["arm"] == "inject_invented" and "invented_code" not in prefix:
        raise InvalidRecord(f"{job_key(job)}: invented arm in a part without invented codes")
    shim = {**prefix, "invented_code": prefix.get("invented_code")}
    return h6.validate_row(row, job, shim, mdigest, raw, gold, journal)


class Coordinator(h6.Coordinator):
    """H6 coordinator (SERVER_LOCK, clearances) over the H7 root; preflight spans all four H7 runs."""

    def acquire(self):
        if (ROOT / "results/h6_prefix/SERVER_LOCK").exists():
            raise StopInvocation("the H6 SERVER_LOCK exists: another client may be using the server (N4)")
        return super().acquire()

    def unresolved_attempts(self) -> list[str]:
        out = []
        for run_dir in sorted(self.root.glob("run_*")):
            if not run_dir.is_dir() or not RUN_NAME.fullmatch(run_dir.name):
                raise StopInvocation(f"{run_dir.name}: unexpected entry under the H7 root; manual review")
            out += preflight_run(self.root, run_dir)
        return out


# ------------------------------------------------------------------------------------------------ runner
class Runner:
    """Serial runner for one part and domain under the shared H7 coordinator (H6 §5/§10 machinery)."""

    def __init__(self, part, domain, root=OUT, design_path=None, data=None, exclusions_path=None, chat=None,
                 environment=None, quiescence_note=None, require_collection=True):
        if part not in PARTS or domain not in DOMAINS:
            raise ValueError((part, domain))
        self.part, self.domain, self.root = part, domain, Path(root)
        self.run_dir = self.root / f"run_{part}_{domain}"
        self.design_path = Path(design_path or self.root / f"design_{part}_{domain}.json")
        self.data = Path(data or dataset_dir(domain))
        self.exclusions_path = Path(exclusions_path or self.root / f"collection_exclusions_{domain}.json")
        self.chat, self.environment = chat or h6.ollama_chat, environment or h6.probe_environment
        self.quiescence_note, self.require_collection = quiescence_note, require_collection
        self.coord = Coordinator(self.root)

    def run(self, limit=None):
        self.coord.acquire()
        try:
            return self._run(limit)
        finally:
            self.coord.release()

    def _preconditions(self):
        """R6: both collections finished and bracketed, exclusions published, implementation hashes unchanged since
        collection (F2 v); F4: every earlier run in the locked order is complete (row set == planned set)."""
        self.collection_impl = None
        if self.require_collection:
            for d in DOMAINS:
                st = collection_status(d, self.root, dataset_dir(d) if d != self.domain else self.data)
                if not (self.root / f"collection_exclusions_{d}.json").is_file():
                    raise StopInvocation(f"{d}: collection exclusions not published (R3/R6)")
                if st["implementation_sha256"] != implementation_hashes():
                    raise StopInvocation("implementation hashes changed since collection; manual review")
                self.collection_impl = st["implementation_sha256"]
        for part, dom in RUN_ORDER[:RUN_ORDER.index((self.part, self.domain))]:
            run_dir = self.root / f"run_{part}_{dom}"
            dp = self.root / f"design_{part}_{dom}.json"
            if not (run_dir / "run_manifest.json").is_file() or not dp.is_file():
                raise StopInvocation(f"run {part}/{dom} must be complete before {self.part}/{self.domain} (locked order)")
            planned = {f"{job_key(j)}.json" for j in planned_jobs(read_json(dp))}
            if preflight_run(self.root, run_dir) or {x.name for x in (run_dir / "rows").glob("*")} != planned:
                raise StopInvocation(f"run {part}/{dom} is not complete; finish it before {self.part}/{self.domain}")

    def _run(self, limit):
        check_code_hashes()
        self._preconditions()
        design = read_json(self.design_path)
        validate_design(design, self.part, self.domain, self.data, self.exclusions_path)
        env = self.environment()
        h6.check_environment(env, {self.domain: read_json(self.data / "manifest.json")})
        manifest = build_run_manifest(self.part, self.domain, self.design_path, self.data, env, self.exclusions_path,
                                      self.root, self.collection_impl)
        for d in (self.run_dir, self.run_dir / "attempts", self.run_dir / "rows", self.coord.clear_dir):
            durable_mkdir(d)
        mpath = self.run_dir / "run_manifest.json"
        if mpath.exists():
            if h6.canonical(read_json(mpath)) != h6.canonical(manifest):
                raise EnvironmentMismatch("run manifest differs from the recomputed one; resume refused")
        else:
            durable_exclusive_write(mpath, manifest)
        mdigest = sha256_file(mpath)
        cleared = self.coord.require_quiescence(self.quiescence_note)
        raws, golds, prefixes = {}, {}, {p["dossier_id"]: p for p in design["prefixes"]}
        done = dispatched = 0
        for job in planned_jobs(design):
            if limit is not None and dispatched >= limit:
                return {"status": "limit_reached", "rows": done, "dispatched": dispatched}
            key, d = job_key(job), job["dossier_id"]
            if d not in raws:
                raws[d], golds[d] = read_json(self.data / "raw" / f"{d}.json"), read_json(self.data / "gold" / f"{d}.json")
            prefix = prefixes[d]
            messages = h6.build_messages(raws[d], job["t"], answer_for(prefix, job["arm"]))
            msha = h6.message_sha(messages)
            ordinals, starts = self._attempts(key, mdigest, msha, job["seed"])
            rpath = self.run_dir / "rows" / f"{key}.json"
            if rpath.exists():
                try:
                    validate_row(read_json(rpath), job, prefix, mdigest, raws[d], golds[d], starts)
                except InvalidRecord as exc:
                    raise StopInvocation(f"existing row invalid: {exc}; manual review") from None
                done += 1
                continue
            for k in ordinals:
                rel = str((self.run_dir / "attempts" / f"{key}_a{k}.json").relative_to(self.root))
                if rel not in cleared:
                    raise StopInvocation(f"{rel}: unresolved attempt without a clearance record")
            history = [{"attempt": k, "outcome": "ambiguous_interrupted", "start": starts[k], "end": None} for k in ordinals]
            row = None
            while row is None:
                k = len(history) + 1
                if k > h6.MAX_ATTEMPTS:
                    row = self._row(job, prefix, mdigest, msha, history, None, "attempts_exhausted", golds[d])
                    break
                start = time.time()
                durable_exclusive_write(self.run_dir / "attempts" / f"{key}_a{k}.json",
                                        {"job": key, "attempt": k, "manifest_sha256": mdigest, "message_sha256": msha,
                                         "seed": job["seed"], "start": start})
                dispatched += 1
                try:
                    raw = self.chat(messages, job["seed"])
                except Exception as exc:
                    cls, reason = h6.classify(exc)
                    history.append({"attempt": k, "outcome": reason, "start": start, "end": time.time()})
                    if cls == h6.TERMINAL:
                        row = self._row(job, prefix, mdigest, msha, history, None, reason, golds[d])
                    elif cls == h6.UNCERTAIN:
                        raise StopInvocation(f"{key}: {reason}; server completion uncertain, attempt {k} consumed; "
                                             "verify quiescence before any further dispatch")
                    continue
                text, meta = h6.parse_envelope(raw)
                history.append({"attempt": k, "outcome": "ok" if text is not None else "invalid_envelope",
                                "start": start, "end": time.time(), **(meta or {})})
                if text is None:
                    if k >= h6.MAX_ATTEMPTS:
                        row = self._row(job, prefix, mdigest, msha, history, None, "invalid_envelope", golds[d])
                    continue
                row = self._row(job, prefix, mdigest, msha, history, text, None, golds[d])
            durable_exclusive_write(rpath, row)
            done += 1
        return {"status": "complete", "rows": done, "dispatched": dispatched}

    def _attempts(self, key, mdigest, msha, seed):
        ordinals, starts = [], {}
        for p in sorted(x for x in (self.run_dir / "attempts").iterdir() if x.name.startswith(f"{key}_a")):
            try:
                a = read_json(p)
            except Exception as exc:
                raise StopInvocation(f"{p.name}: incomplete or unreadable attempt record ({exc!r}); manual review") from None
            try:
                k = h6.validate_attempt(a, p.name, key, mdigest, msha, seed)
            except InvalidRecord as exc:
                raise StopInvocation(f"{exc}; manual review") from None
            ordinals.append(k)
            starts[k] = a["start"]
        if sorted(ordinals) != list(range(1, len(ordinals) + 1)):
            raise StopInvocation(f"{key}: attempt ordinals {sorted(ordinals)} are not 1..n; manual review")
        return sorted(ordinals), starts

    def _row(self, job, prefix, mdigest, msha, history, text, missing_reason, gold):
        row = {**{k: job[k] for k in h6.JOB_FIELDS}, "manifest_sha256": mdigest, "message_sha256": msha,
               "injected_code": None if job["arm"] == "original" else answer_for(prefix, job["arm"]),
               "model_digest": h6.FROZEN_DIGEST, "attempts": history, "synthetic": False}
        if missing_reason:
            return {**row, "answer": None, "label": "missing", "reason": missing_reason}
        g = grade_answer(text, gold["turns"][job["t"]], gold["all_codes"])
        return {**row, "answer": text, "label": g["label"], "reason": g["reason"]}


def load_run(part, domain, root=OUT, design_path=None, data=None, exclusions_path=None):
    """Validated loading: design rebuilds; manifest binds design/protocol; row set == planned set; rows and journals valid."""
    root = Path(root)
    design_path = Path(design_path or root / f"design_{part}_{domain}.json")
    data = Path(data or dataset_dir(domain))
    design = read_json(design_path)
    validate_design(design, part, domain, data, Path(exclusions_path or root / f"collection_exclusions_{domain}.json"))
    run_dir = root / f"run_{part}_{domain}"
    mpath = run_dir / "run_manifest.json"
    if not mpath.is_file():
        raise InvalidRecord(f"{part}/{domain}: no run manifest")
    manifest = read_json(mpath)
    exclusions_path = Path(exclusions_path or root / f"collection_exclusions_{domain}.json")
    if manifest.get("design_sha256") != sha256_file(design_path) or manifest.get("protocol_sha256") != protocol_sha() \
            or manifest.get("amendment_sha256") != amendment_sha() \
            or (manifest.get("part"), manifest.get("domain")) != (part, domain) \
            or h6._resolve(manifest.get("design_path", "")).resolve() != design_path.resolve() \
            or h6._resolve(manifest.get("dataset_dir", "")).resolve() != data.resolve() \
            or h6._resolve(manifest.get("exclusions_path", "")).resolve() != exclusions_path.resolve():
        raise InvalidRecord(f"{part}/{domain}: run manifest does not bind this design/protocol/data/exclusions")
    unresolved = preflight_run(root, run_dir)
    if unresolved:
        raise InvalidRecord(f"{part}/{domain}: unresolved attempts {unresolved[:3]}")
    jobs = planned_jobs(design)
    names = {p.name for p in (run_dir / "rows").glob("*")}
    if names != {f"{job_key(j)}.json" for j in jobs}:
        raise InvalidRecord(f"{part}/{domain}: row set differs from the planned job set")
    return design, [read_json(run_dir / "rows" / f"{job_key(j)}.json") for j in jobs]


# ------------------------------------------------------------------------------------------------ analysis (§6-§9, R7, R8, R11, O1)
def eb_interval(x, alpha):
    x = np.asarray(x, float)
    r = h6.eb_radius(x, alpha / 2)
    return None if r is None else [max(-1.0, float(x.mean() - r)), min(1.0, float(x.mean() + r))]


def _check_complete(design, rows):
    planned = {job_key(j) for j in planned_jobs(design)}
    keys = [job_key(r) for r in rows]
    if len(keys) != len(planned) or set(keys) != planned:
        raise ValueError(f"{design['part']}/{design['domain']}: rows are not exactly the planned job set")


def contrast(design, rows, a, b, outcome="H", alpha=ALPHA_SECONDARY, copy_code_arm=None, dossiers=None, seed=SEED,
             boot=h6.BOOT, planned_check=True):
    """H6 contrast with explicit alpha (recorded in the output) and the part's arms. `planned_check=False` lets the
    H6 regression test reuse it on H6 rows."""
    if planned_check:
        _check_complete(design, rows)
    lab = {(r["dossier_id"], r["r"], r["arm"]): r for r in rows}
    prefixes = [p for p in design["prefixes"] if dossiers is None or p["dossier_id"] in dossiers]
    deltas, lows, highs, copy_d, other_d, usable = [], [], [], [], [], 0
    for p in prefixes:
        d = p["dossier_id"]
        code = None if copy_code_arm is None else answer_for(p, copy_code_arm)
        diffs, cd, od, lo_d, hi_d = [], [], [], [], []
        for r in range(design["replicates"]):
            ra, rb = lab[(d, r, a)], lab[(d, r, b)]
            la, lb = ra["label"], rb["label"]
            La, Ua = h6._ind(la, outcome)
            Lb, Ub = h6._ind(lb, outcome)
            lo_d.append(La - Ub)
            hi_d.append(Ua - Lb)
            if la in ("G", "U", "H") and lb in ("G", "U", "H"):
                diffs.append(float(la == outcome) - float(lb == outcome))
                if code is not None:
                    cp = lambda row: float((row["answer"] or "").strip().upper() == code)
                    ha, hb = float(la == "H"), float(lb == "H")
                    cd.append(ha * cp(ra) - hb * cp(rb))
                    od.append(ha * (1 - cp(ra)) - hb * (1 - cp(rb)))
        lows.append(float(np.mean(lo_d)))
        highs.append(float(np.mean(hi_d)))
        if diffs:
            usable += len(diffs)
            deltas.append(float(np.mean(diffs)))
            if code is not None:
                copy_d.append(float(np.mean(cd)))
                other_d.append(float(np.mean(od)))
    dl = np.array(deltas)
    rng = np.random.default_rng(seed)
    out = {"contrast": f"{a} - {b}", "outcome": outcome, "alpha": alpha, "confidence": 1 - alpha,
           "n_planned_dossiers": len(prefixes), "n_resolved_dossiers": len(dl), "usable_pairs": usable,
           "robust_interval": h6.robust_interval(lows, highs, alpha) if len(prefixes) >= 2 else None,
           "bounds_mean": [float(np.mean(lows)), float(np.mean(highs))] if prefixes else None}
    out["reading"] = h6.reading(out["robust_interval"])
    if len(dl):
        better, worse = int(np.sum(dl < 0)), int(np.sum(dl > 0))
        bs = [dl[rng.integers(0, len(dl), len(dl))].mean() for _ in range(boot)]
        bb = [float(np.dot(rng.dirichlet(np.ones(len(dl))), dl)) for _ in range(boot)]
        out.update({"delta_cp": float(dl.mean()), "eb_interval_resolved": eb_interval(dl, alpha),
                    "boot95": [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
                    "bayes_boot95": [float(np.quantile(bb, .025)), float(np.quantile(bb, .975))],
                    "better": better, "worse": worse, "ties": int(np.sum(dl == 0)),
                    "sparse_unreliable": bool(better + worse < 5), "sign_test_p": h6._sign_test(better, worse)})
        if copy_code_arm is not None:
            out["decomposition"] = {"copy_code_arm": copy_code_arm, "copy_component": float(np.mean(copy_d)),
                                    "other_H_component": float(np.mean(other_d))}
    return out


def part_b_label(interval, delta=DELTA) -> dict:
    """R8: exactly one of six labels (strict inequalities on unrounded endpoints) plus the equivalence flag."""
    if interval is None:
        return {"label": "unavailable", "equivalent_within_delta": False}
    lo, hi = interval
    if lo > delta:
        lab = "increase larger than delta"
    elif lo > 0 and hi >= delta:
        lab = "increase"
    elif lo > 0 and hi < delta:
        lab = "increase smaller than delta"
    elif hi < 0:
        lab = "decrease"
    elif lo <= 0 and hi < delta:
        lab = "no increase larger than delta"
    else:
        lab = "inconclusive"
    return {"label": lab, "equivalent_within_delta": bool(-delta < lo and hi < delta)}


def part_b_statements(interval, delta=DELTA) -> dict:
    lo, hi = interval if interval else (None, None)
    return {"increase": bool(interval and lo > 0), "no increase larger than delta": bool(interval and hi < delta),
            "decrease": bool(interval and hi < 0), "equivalent within delta": bool(interval and -delta < lo and hi < delta)}


def part_a_reading(interval) -> str:
    return h6.reading(interval)


def arm_rates(design, rows, dossiers=None):
    sel = {p["dossier_id"] for p in design["prefixes"] if dossiers is None or p["dossier_id"] in dossiers}
    out = {}
    for arm in ARMS[design["part"]]:
        labs = [r["label"] for r in rows if r["arm"] == arm and r["dossier_id"] in sel]
        res = [x for x in labs if x in ("G", "U", "H")]
        out[arm] = {"n_rows": len(labs), "n_resolved": len(res),
                    **{f"{k}_count": sum(x == k for x in labs) for k in ("G", "U", "H", "P", "missing")},
                    "H_rate": (sum(x == "H" for x in res) / len(res)) if res else None,
                    "U_rate": (sum(x == "U" for x in res) / len(res)) if res else None}
    return out


def copy_rates(design, rows, dossiers=None):
    pre = {p["dossier_id"]: p for p in design["prefixes"]}
    code_arms = [a for a in ARMS[design["part"]] if a != "original"]
    out = {}
    for arm in ARMS[design["part"]]:
        R_ = [r for r in rows if r["arm"] == arm and r["answer"] is not None and (dossiers is None or r["dossier_id"] in dossiers)]
        out[arm] = {c: (sum((r["answer"] or "").strip().upper() == answer_for(pre[r["dossier_id"]], c) for r in R_) / len(R_))
                    if R_ else None for c in code_arms}
        out[arm]["n_answers"] = len(R_)
    return out


def _contrasts_for(part):
    if part == "A":
        return (("inject_swap", "original", "inject_swap"),)
    return (("inject_swap", "original", "inject_swap"), ("inject_invented", "original", "inject_invented"),
            ("inject_swap", "inject_invented", None))


def analyse_part(design, rows) -> dict:
    _check_complete(design, rows)
    part = design["part"]
    prim = contrast(design, rows, "inject_swap", "original", "H", ALPHA_PRIMARY, "inject_swap")
    prim.pop("reading")                                  # F5: the protocol reading is primary_reading only
    res = {"part": part, "domain": design["domain"], "n_dossiers": len(design["prefixes"]), "planned_jobs": len(rows),
           "population": design["population"], "n_excluded_uncollected": design["n_excluded_uncollected"],
           "n_turns_excluded_bare_code": design["n_turns_excluded_bare_code"], "swap_rule_counts": design["swap_rule_counts"],
           "primary": prim, "arm_rates": arm_rates(design, rows), "copy_rates": copy_rates(design, rows),
           "secondary": {}, "strata": {}}
    if part == "A":
        res["primary_reading"] = part_a_reading(prim["robust_interval"])
    else:
        res["primary_reading"] = part_b_label(prim["robust_interval"])
        res["primary_statements"] = part_b_statements(prim["robust_interval"])
    for a, b, code_arm in _contrasts_for(part):
        for outcome in ("H", "U"):
            res["secondary"][f"{outcome}: {a} - {b}"] = contrast(design, rows, a, b, outcome, ALPHA_SECONDARY,
                                                                 code_arm if outcome == "H" else None)
    for var in ("same_entity", "same_field", "next_is_code"):
        for val in (True, False):
            ds = {p["dossier_id"] for p in design["prefixes"] if p["strata"][var] is val}
            key = f"{var}={val}"
            if not ds:
                res["strata"][key] = "empty"
                continue
            entry = {"n_dossiers": len(ds), "arm_rates": arm_rates(design, rows, ds)}
            for a, b, code_arm in _contrasts_for(part):
                for outcome in ("H", "U"):
                    c = contrast(design, rows, a, b, outcome, ALPHA_SECONDARY, code_arm if outcome == "H" else None, dossiers=ds)
                    entry[f"{outcome}: {a} - {b}"] = {k: c.get(k) for k in h6.STRATUM_FIELDS + ("alpha", "decomposition")}
            res["strata"][key] = entry
    if part == "A":                                               # R11 split (descriptive, 95%)
        split = {}
        for name, val in (("same_item", True), ("different_entity", False)):
            ds = {p["dossier_id"] for p in design["prefixes"] if p["strata"]["same_entity"] is val}
            split[name] = ({"n_dossiers": len(ds), "copy_rates": copy_rates(design, rows, ds),
                            "H: inject_swap - original": contrast(design, rows, "inject_swap", "original", "H",
                                                                  ALPHA_SECONDARY, "inject_swap", dossiers=ds)}
                           if ds else "empty")
        res["composition_split"] = split
    return res


def analyse(designs: dict, rows: dict) -> dict:
    """One analysis over all four runs (R13). designs/rows keyed by (part, domain)."""
    need = {(p, d) for p in PARTS for d in DOMAINS}
    if set(designs) != need or set(rows) != need:
        raise ValueError("the H7 analysis requires all four runs, complete")
    out = {"experiment": "H7", **bindings(), "synthetic": False, "delta": DELTA,
           "alpha_primary": ALPHA_PRIMARY, "alpha_secondary": ALPHA_SECONDARY,
           "parts": {f"{p}/{d}": analyse_part(designs[(p, d)], rows[(p, d)]) for p, d in sorted(need)}}
    A_r, A_c = out["parts"]["A/registry"], out["parts"]["A/clinical"]
    B_r, B_c = out["parts"]["B/registry"], out["parts"]["B/clinical"]
    rep_b = {s: bool(B_r["primary_statements"][s] and B_c["primary_statements"][s]) for s in B_r["primary_statements"]}
    out["decisions"] = {
        "A": {"registry_reading": A_r["primary_reading"], "registry_interval_97_5": A_r["primary"]["robust_interval"],
              "clinical_reading": A_c["primary_reading"], "clinical_interval_97_5": A_c["primary"]["robust_interval"],
              "replicated_increase": A_r["primary_reading"] == "increase" and A_c["primary_reading"] == "increase"},
        "B": {"registry_label": B_r["primary_reading"], "registry_interval_97_5": B_r["primary"]["robust_interval"],
              "clinical_label": B_c["primary_reading"], "clinical_interval_97_5": B_c["primary"]["robust_interval"],
              "registry_statements": B_r["primary_statements"], "replicated_statements": rep_b,
              "clinical_original_H_rate": B_c["arm_rates"]["original"]["H_rate"]},
    }
    o1 = {"tested": A_r["primary_reading"] == "increase"}       # O1 fixed sequence within Part A's alpha
    if o1["tested"]:
        for dom, res, design_key in (("registry", A_r, ("A", "registry")), ("clinical", A_c, ("A", "clinical"))):
            d = designs[design_key]
            ds = {p["dossier_id"] for p in d["prefixes"] if not p["strata"]["same_entity"]}
            c = contrast(d, rows[design_key], "inject_swap", "original", "H", ALPHA_PRIMARY, dossiers=ds)
            o1[dom] = {"n_dossiers": len(ds), "interval_97_5": c["robust_interval"], "reading": c["reading"],
                       "delta_cp": c.get("delta_cp")}
        o1["registry_increase"] = o1["registry"]["reading"] == "increase"
        o1["replicated"] = o1["registry_increase"] and o1["clinical"]["reading"] == "increase"
    out["decisions"]["O1_different_entity"] = o1
    return out
