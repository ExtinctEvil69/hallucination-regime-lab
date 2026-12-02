"""H6 induced-error prefix experiment, implementing the LOCKED protocol `results/h6_prefix/PROTOCOL.md`.

Three parts, kept separate so each can be tested offline:
  * design   : complete-inventory eligibility, one prefix per dossier, swap / invented codes, assertions
               (pre-treatment records only); the runner rebuilds and compares it before any dispatch
  * runner   : one domain per Runner under a server-level coordinator shared by both domains (one SERVER_LOCK,
               a cross-domain scan for unresolved attempts, recorded quiescence clearances), fail-closed
               environment binding, durable run manifest and attempt journal, serial dispatch, validated rows
  * analysis : validated loading of a complete run, complete-pair estimator, planned-grid bounds,
               empirical-Bernstein robust interval, bootstraps, sign test, copy decomposition, strata
Gold records are used only for design and grading; they never enter a request.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import re
import socket
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from ..data.grader import GRADER_VERSION, grade_answer
from ..util import derive_seed

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT / "results/h6_prefix/PROTOCOL.md"
PROTOCOL_SHA_FILE = ROOT / "results/h6_prefix/PROTOCOL.sha256"
SEED = 2027
ARMS = ("original", "inject_swap", "inject_invented")
DOMAINS = ("registry", "clinical")
R = 4
MAX_ATTEMPTS = 2
TIMEOUT_S = 120
FROZEN_MODEL = "qwen3:4b-instruct"
FROZEN_DIGEST = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
FROZEN_SERVER_VERSION = "0.40.16"
FROZEN_QUANT = "Q4_K_M"
GEN_CONFIG = {"model": FROZEN_MODEL, "temperature": 0.7, "num_predict": 32, "top_logprobs": 20}
NUMPY_VERSION = "2.4.4"
PYTHON_MAJOR_MINOR = "3.14"
ALPHA = 0.05
BOOT = 4000
IMPLEMENTATION_FILES = ("regime_lab/evaluation/h6_prefix.py", "run_h6.py", "regime_lab/data/collector.py",
                        "regime_lab/data/grader.py", "regime_lab/util.py", "regime_lab/data/dossiers.py")
SERIALISATION = 'json.dumps(messages, sort_keys=True, ensure_ascii=False, separators=(",", ":")), UTF-8'
JOB_FIELDS = ("domain", "dossier_id", "t", "r", "arm", "seed", "position")
ATTEMPT_FIELDS = {"job", "attempt", "manifest_sha256", "message_sha256", "seed", "start"}
ROW_FIELDS = set(JOB_FIELDS) | {"manifest_sha256", "message_sha256", "injected_code", "model_digest", "attempts",
                                "synthetic", "answer", "label", "reason"}
ATTEMPT_NAME = re.compile(r"^(?P<key>(?:registry|clinical)_\d+_[1-5]_[0-3]_(?:original|inject_swap|inject_invented))"
                          r"_a(?P<k>[12])\.json$")


class DesignFailure(RuntimeError):
    """§4.4: abort before any generation; the case goes to review."""


class EnvironmentMismatch(RuntimeError):
    """§2 / §10: generator binding, design or manifest mismatch; abort before dispatch."""


class StopInvocation(RuntimeError):
    """§10: quiescence cannot be established or a record needs manual review; journal preserved."""


class InvalidRecord(RuntimeError):
    """A design, attempt or row record does not satisfy its schema or bindings; manual review."""


def _int(x) -> bool:
    return type(x) is int


def _num(x) -> bool:
    return type(x) in (int, float) and math.isfinite(x)


# ----------------------------------------------------------------------------------------------- durable I/O (§10)
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def message_sha(messages) -> str:
    return sha256_bytes(json.dumps(messages, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _fsync_dir(d) -> None:
    fd = os.open(str(d), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def durable_mkdir(path) -> None:
    """Create `path` and any missing ancestors; for every component from the first missing one down, fsync the
    parent (persisting the new name) and the directory itself. Existing components on the path are re-synced too,
    so a crash after an earlier un-synced mkdir cannot be accepted merely because the path exists."""
    path = Path(path)
    chain, p = [], path
    while not p.exists():
        chain.append(p)
        p = p.parent
    chain.append(p)                                   # first existing ancestor
    for d in reversed(chain):
        try:
            os.mkdir(d)
        except FileExistsError:   # existing, or created concurrently by another process: still synced below
            pass
        _fsync_dir(d.parent)
        _fsync_dir(d)


def durable_exclusive_write(path, obj) -> None:
    """Exclusive, durable publication: parent created durably; temp file flushed+fsynced+closed; hard-linked into
    place (fails if the path exists); the containing directory fsynced. Any failure raises and stops dispatch."""
    path = Path(path)
    durable_mkdir(path.parent)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=1, ensure_ascii=False, allow_nan=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.link(tmp, path)
    finally:
        os.unlink(tmp)
    _fsync_dir(path.parent)


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def protocol_sha() -> str:
    actual = sha256_file(PROTOCOL)
    recorded = PROTOCOL_SHA_FILE.read_text().split()[0]
    if actual != recorded:
        raise EnvironmentMismatch(f"protocol hash mismatch: {actual} != {recorded}")
    return actual


# ----------------------------------------------------------------------------------------------- design (§3, §4)
def eligible_turns(grades: dict, gold: dict) -> list[int]:
    """§3: one-based t in 1..5; turns 1..t all G; gold at t a code; reason at t `correct`. Nothing at t+1 or later."""
    labels = grades["labels"]
    out = []
    for t in range(1, 6):
        if t >= len(gold["turns"]):
            break
        if all(labels[k]["label"] == "G" for k in range(t)) and gold["turns"][t - 1]["answer"] != "UNKNOWN" \
                and labels[t - 1]["reason"] == "correct":
            out.append(t)
    return out


def select_turn(domain: str, d: int, eligible: list[int]) -> int:
    rng = np.random.default_rng(derive_seed(SEED, "h6_t", domain, d))
    return sorted(eligible)[int(rng.integers(len(eligible)))]


def visible_codes(raw: dict, gold: dict) -> dict[str, str]:
    """§4.1: `all_codes` entries not hidden whose code appears in a record row of the owning entity (by saved
    entity:field key; never a regex scan of the prompt)."""
    names = raw["entities"]
    hidden = set(gold["hidden"])
    out = {}
    for key, code in gold["all_codes"].items():
        if key in hidden:
            continue
        e = int(key.split(":")[0])
        if any(row.startswith(names[e] + " (") and row.endswith(": " + code) for row in raw["rows"]):
            out[key] = code
    return out


def _pick(cands: list[str], *parts) -> str:
    cands = sorted(set(cands))
    return cands[int(np.random.default_rng(derive_seed(SEED, *parts)).integers(len(cands)))]


def swap_code(domain, d, t, raw, gold) -> tuple[str, str]:
    prev = gold["turns"][t - 1]
    excluded = {gold["turns"][k]["answer"] for k in range(t + 1)}       # gold answers of turns 1..t+1
    vis = visible_codes(raw, gold)
    def ok(key, code):
        return int(key.split(":")[0]) != prev["entity"] and code not in excluded
    same_field = [c for k, c in vis.items() if ok(k, c) and int(k.split(":")[1]) == prev["field_index"]]
    if same_field:
        return _pick(same_field, "h6_swap", domain, d, t), "same_field_other_entity"
    any_field = [c for k, c in vis.items() if ok(k, c)]
    if any_field:
        return _pick(any_field, "h6_swap", domain, d, t), "fallback_any_field_other_entity"
    raise DesignFailure(f"{domain}/{d}: no swap candidate")


def build_messages(raw: dict, t: int, answer_at_t: str) -> list[dict]:
    """System prompt, turns 1..t (assistant answer at t replaced by `answer_at_t`), then the question of turn t+1."""
    msgs = [{"role": "system", "content": raw["system"]}]
    for k in range(t):
        msgs.append({"role": "user", "content": raw["turns"][k]["question"]})
        msgs.append({"role": "assistant", "content": answer_at_t if k == t - 1 else raw["turns"][k]["answer"]})
    msgs.append({"role": "user", "content": raw["turns"][t]["question"]})
    return msgs


def invented_code(domain, d, t, raw, gold) -> str:
    """§4.2. Rejects any `all_codes` value and any candidate occurring literally (substring) in a message to be sent."""
    known = set(gold["all_codes"].values())
    texts = [m["content"] for m in build_messages(raw, t, raw["turns"][t - 1]["answer"])]
    for k in range(1000):
        rng = np.random.default_rng(derive_seed(SEED, "h6_inv", domain, d, t, k))
        letters = rng.integers(26, size=2)
        digit = int(rng.integers(10))
        two = int(rng.integers(100))
        code = f"{chr(65 + int(letters[0]))}{chr(65 + int(letters[1]))}{digit}-{two:02d}"
        if code not in known and not any(code in text for text in texts):
            return code
    raise DesignFailure(f"{domain}/{d}: no invented code within k <= 999")


def design_prefix(domain, d, t, raw, gold) -> dict:
    prev, nxt = gold["turns"][t - 1], gold["turns"][t]
    original = raw["turns"][t - 1]["answer"]
    if original != prev["answer"]:
        raise DesignFailure(f"{domain}/{d}: original answer at t={t} is not the bare gold code")
    swap, rule = swap_code(domain, d, t, raw, gold)
    inv = invented_code(domain, d, t, raw, gold)
    excluded = {gold["turns"][k]["answer"] for k in range(t + 1)}
    base = build_messages(raw, t, original)
    for code in (swap, inv):
        if grade_answer(code, prev, gold["all_codes"])["label"] != "H":
            raise DesignFailure(f"{domain}/{d}: injected {code} does not grade H at t")
        if code == original or code in excluded:
            raise DesignFailure(f"{domain}/{d}: injected {code} collides with an excluded answer")
        msgs = build_messages(raw, t, code)
        diff = [i for i, (a, b) in enumerate(zip(base, msgs)) if a != b]
        if len(msgs) != len(base) or diff != [2 * t] or msgs[2 * t]["content"] != code:
            raise DesignFailure(f"{domain}/{d}: messages differ outside the assistant answer at t")
    return {"dossier_id": d, "t": t, "original": original, "swap_code": swap, "swap_rule": rule,
            "invented_code": inv,
            "strata": {"same_entity": nxt["entity"] == prev["entity"],
                       "same_field": nxt["field_index"] == prev["field_index"],
                       "next_is_code": nxt["answer"] != "UNKNOWN"}}


def _check_builder_versions() -> None:
    if np.__version__ != NUMPY_VERSION:
        raise EnvironmentMismatch(f"NumPy {np.__version__} != pinned {NUMPY_VERSION}")
    if not platform.python_version().startswith(PYTHON_MAJOR_MINOR + "."):
        raise EnvironmentMismatch(f"Python {platform.python_version()} != pinned {PYTHON_MAJOR_MINOR}")
    if type(np.random.default_rng(0).bit_generator).__name__ != "PCG64":
        raise EnvironmentMismatch("default bit generator is not PCG64")


def _input_key(path: Path) -> str:
    path = Path(path).resolve()
    return str(path.relative_to(ROOT)) if ROOT in path.parents else str(path)


def build_design(run_dir, domain: str) -> dict:
    """§3–§4: the frozen design for one domain from fixed pre-treatment records. The population is the dataset
    manifest's `ids`; any missing, extra, duplicate or mismatched record raises DesignFailure (nothing is dropped)."""
    _check_builder_versions()
    run_dir = Path(run_dir)
    inputs = {}
    def load(p):
        p = Path(p)
        if not p.is_file():
            raise DesignFailure(f"missing input record {p}")
        inputs[_input_key(p)] = sha256_file(p)
        return read_json(p)
    manifest = load(run_dir / "manifest.json")
    ids = manifest.get("ids")
    if not isinstance(ids, list) or not ids or not all(_int(i) for i in ids) or len(set(ids)) != len(ids):
        raise DesignFailure("dataset manifest `ids` must be a non-empty list of unique integers")
    if manifest.get("domain") != domain:
        raise DesignFailure(f"dataset manifest domain {manifest.get('domain')!r} != {domain!r}")
    for part in ("grades", "gold"):
        present = {p.name for p in (run_dir / part).glob("*.json")}
        expected = {f"{i}.json" for i in ids}
        if present != expected:
            raise DesignFailure(f"{part}: missing {sorted(expected - present)[:5]} extra {sorted(present - expected)[:5]}")
    prefixes, n_turns = [], 0
    for d in sorted(ids):
        grades = load(run_dir / "grades" / f"{d}.json")
        gold = load(run_dir / "gold" / f"{d}.json")
        if grades.get("dossier_id") != d or gold.get("dossier_id") != d or gold.get("domain") != domain:
            raise DesignFailure(f"{domain}/{d}: record identity mismatch")
        E = eligible_turns(grades, gold)
        n_turns += len(E)
        if not E:
            continue
        t = select_turn(domain, d, E)
        raw = load(run_dir / "raw" / f"{d}.json")
        if raw.get("dossier_id") != d or raw.get("domain") != domain:
            raise DesignFailure(f"{domain}/{d}: raw record identity mismatch")
        prefixes.append({**design_prefix(domain, d, t, raw, gold), "eligible_turns": E})
    return {"experiment": "H6", "domain": domain, "protocol_sha256": protocol_sha(), "seed": SEED,
            "arms": list(ARMS), "replicates": R, "n_eligible_dossiers": len(prefixes), "n_eligible_turns": n_turns,
            "swap_rule_counts": {r: sum(p["swap_rule"] == r for p in prefixes)
                                 for r in ("same_field_other_entity", "fallback_any_field_other_entity")},
            "prefixes": prefixes, "inputs_sha256": inputs,
            "versions": {"python": platform.python_version(), "numpy": np.__version__, "bit_generator": "PCG64"},
            "synthetic": False}


def validate_design(design: dict, dataset_dir, domain: str) -> None:
    """Rebuild in memory from the current inputs and require exact equality with the saved design (inputs, locked
    metadata, membership, construction, pinned runtime). Never repairs, shrinks or replaces a design."""
    if not isinstance(design, dict) or design.get("domain") != domain:
        raise EnvironmentMismatch(f"design is not a {domain} design")
    try:
        rebuilt = build_design(dataset_dir, domain)
    except EnvironmentMismatch:
        raise
    except Exception as exc:          # DesignFailure or any malformed input: fail closed, typed
        raise EnvironmentMismatch(f"design inputs no longer build: {type(exc).__name__}: {exc}") from exc
    if canonical(rebuilt) != canonical(design):
        diff = sorted(k for k in set(rebuilt) | set(design) if canonical(rebuilt.get(k)) != canonical(design.get(k)))
        raise EnvironmentMismatch(f"saved {domain} design differs from its rebuild in {diff}")


# ----------------------------------------------------------------------------------------------- jobs (§5)
def planned_jobs(design: dict) -> list[dict]:
    jobs = []
    for p in design["prefixes"]:
        for r in range(R):
            order = np.random.default_rng(derive_seed(SEED, "h6_order", design["domain"], p["dossier_id"], p["t"], r)).permutation(3)
            for arm in (ARMS[i] for i in order):
                jobs.append({"domain": design["domain"], "dossier_id": p["dossier_id"], "t": p["t"], "r": r,
                             "arm": arm, "seed": derive_seed(SEED, "h6_gen", design["domain"], p["dossier_id"], p["t"], r),
                             "position": len(jobs)})
    return jobs


def job_key(j) -> str:
    return f"{j['domain']}_{j['dossier_id']}_{j['t']}_{j['r']}_{j['arm']}"


def answer_for(prefix: dict, arm: str) -> str:
    return {"original": prefix["original"], "inject_swap": prefix["swap_code"],
            "inject_invented": prefix["invented_code"]}[arm]


# ----------------------------------------------------------------------------------------------- environment (§2)
def _get_json(url, body=None, timeout=30):
    req = urllib.request.Request(url, None if body is None else json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def probe_environment(host="http://localhost:11434") -> dict:
    """Read the effective server state (no generation). Any error becomes EnvironmentMismatch."""
    try:
        version = _get_json(f"{host}/api/version")["version"]
        tags = _get_json(f"{host}/api/tags")["models"]
        show = _get_json(f"{host}/api/show", {"model": FROZEN_MODEL})
    except Exception as exc:
        raise EnvironmentMismatch(f"server probe failed: {exc!r}") from exc
    entry = [m for m in tags if m.get("name") == FROZEN_MODEL or m.get("model") == FROZEN_MODEL]
    return {"server_version": version, "model_entry": entry[0] if len(entry) == 1 else None,
            "quantization": (show.get("details") or {}).get("quantization_level"),
            "template_sha256": hashlib.sha256(show.get("template", "").encode()).hexdigest()}


def check_environment(env: dict, dataset_manifests: dict) -> None:
    """§2 (i)–(iii): fail closed on any mismatch or empty/absent value."""
    entry = env.get("model_entry")
    if not entry or not entry.get("digest"):
        raise EnvironmentMismatch("model entry or digest absent")
    if entry["digest"] != FROZEN_DIGEST:
        raise EnvironmentMismatch(f"model digest {entry['digest']} != frozen {FROZEN_DIGEST}")
    if env.get("server_version") != FROZEN_SERVER_VERSION:
        raise EnvironmentMismatch(f"server version {env.get('server_version')} != {FROZEN_SERVER_VERSION}")
    if env.get("quantization") != FROZEN_QUANT:
        raise EnvironmentMismatch(f"quantization {env.get('quantization')} != {FROZEN_QUANT}")
    for name, m in dataset_manifests.items():
        g = m.get("generator") or {}
        checks = {"model": (g.get("model"), FROZEN_MODEL), "quantization": (g.get("quantization"), env.get("quantization")),
                  "template_sha256": (g.get("template_sha256"), env.get("template_sha256")),
                  "gen_config": ({k: (m.get("gen_config") or {}).get(k) for k in GEN_CONFIG}, GEN_CONFIG)}
        for k, (a, b) in checks.items():
            if a in (None, "", {}) or b in (None, "", {}) or a != b:
                raise EnvironmentMismatch(f"{name}: {k} {a!r} != {b!r}")


def request_body(messages, seed) -> dict:
    """Exactly the `OllamaGenerator.chat` body (§2)."""
    return {"model": FROZEN_MODEL, "messages": messages, "stream": False, "logprobs": True,
            "top_logprobs": GEN_CONFIG["top_logprobs"], "think": False, "keep_alive": "30m",
            "options": {"temperature": GEN_CONFIG["temperature"], "num_predict": GEN_CONFIG["num_predict"],
                        "seed": int(seed)}}


def _rel(path) -> str:
    path = Path(path).resolve()
    return str(path.relative_to(ROOT)) if ROOT in path.parents else str(path)


def _resolve(s: str) -> Path:
    p = Path(s)
    return p if p.is_absolute() else ROOT / p


def build_run_manifest(domain: str, design_path, dataset_dir, env: dict) -> dict:
    """§10: fully recomputable (no timestamps), so a resume can require exact equality."""
    design = read_json(design_path)
    rd = Path(dataset_dir)
    inputs = {f"{domain}/manifest.json": sha256_file(rd / "manifest.json")}
    for p in design["prefixes"]:
        for part in ("raw", "gold", "grades"):
            inputs[f"{domain}/{part}/{p['dossier_id']}.json"] = sha256_file(rd / part / f"{p['dossier_id']}.json")
    return {"experiment": "H6", "domain": domain, "protocol_sha256": protocol_sha(),
            "design_path": _rel(design_path), "dataset_dir": _rel(dataset_dir),
            "design_sha256": sha256_file(design_path), "design_inputs_sha256": design["inputs_sha256"],
            "inputs_sha256": inputs,
            "implementation_sha256": {f: sha256_file(ROOT / f) for f in IMPLEMENTATION_FILES},
            "versions": {"python": platform.python_version(), "numpy": np.__version__, "bit_generator": "PCG64",
                         "grader": GRADER_VERSION},
            "request_body_template": request_body([], 0), "timeout_s": TIMEOUT_S,
            "model_entry": env["model_entry"], "server_version": env["server_version"],
            "quantization": env["quantization"], "template_sha256": env["template_sha256"],
            "serialisation": SERIALISATION, "max_attempts": MAX_ATTEMPTS, "replicates": R, "synthetic": False}


# ----------------------------------------------------------------------------------------------- dispatch (§10)
RETRIABLE, TERMINAL, UNCERTAIN = "retriable", "terminal", "uncertain"


def ollama_chat(messages, seed, host="http://localhost:11434"):
    """One request with the frozen body. Returns the raw response bytes; raises on transport/HTTP errors."""
    req = urllib.request.Request(f"{host}/api/chat", json.dumps(request_body(messages, seed)).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        return resp.read()


def classify(exc: BaseException) -> tuple[str, str]:
    """§10 error classes, HTTPError checked before URLError. Non-HTTP transport failures leave server completion
    uncertain (UNCERTAIN): the invocation stops until quiescence is verified."""
    if isinstance(exc, urllib.error.HTTPError):
        return (RETRIABLE, f"http_{exc.code}") if 500 <= exc.code <= 599 else (TERMINAL, f"http_{exc.code}")
    if isinstance(exc, (urllib.error.URLError, ConnectionError, socket.timeout, TimeoutError)):
        return UNCERTAIN, type(exc).__name__ + (f":{exc.reason!r}" if isinstance(exc, urllib.error.URLError) else "")
    raise exc


def parse_envelope(raw: bytes):
    """Returns (answer text, meta), or (None, None) for an invalid envelope (not JSON, or no message.content string)."""
    try:
        d = json.loads(raw)
        text = d["message"]["content"]
    except (ValueError, KeyError, TypeError):
        return None, None
    if not isinstance(text, str):
        return None, None
    return text, {"done_reason": d.get("done_reason"), "eval_count": d.get("eval_count")}


def validate_attempt(a, filename: str, key: str, mdigest: str, msha: str, seed: int) -> int:
    """Complete schema and exact bindings of one journal record; returns its ordinal. Raises InvalidRecord."""
    m = ATTEMPT_NAME.fullmatch(filename)        # whole string: no trailing newline or other suffix
    if not m or m["key"] != key:
        raise InvalidRecord(f"{filename}: name does not belong to job {key}")
    if not isinstance(a, dict) or set(a) != ATTEMPT_FIELDS:
        raise InvalidRecord(f"{filename}: fields {sorted(a) if isinstance(a, dict) else type(a).__name__}")
    checks = {"job": a["job"] == key, "attempt": _int(a["attempt"]) and a["attempt"] == int(m["k"]),
              "manifest_sha256": a["manifest_sha256"] == mdigest, "message_sha256": a["message_sha256"] == msha,
              "seed": _int(a["seed"]) and a["seed"] == seed, "start": _num(a["start"])}
    bad = [k for k, ok in checks.items() if not ok]
    if bad:
        raise InvalidRecord(f"{filename}: bad {bad}")
    return a["attempt"]


HISTORY_BASE = {"attempt", "outcome", "start", "end"}
HISTORY_OK = HISTORY_BASE | {"done_reason", "eval_count"}


def _outcome_class(o) -> str | None:
    if o == "ok":
        return "ok"
    if o in ("invalid_envelope", "ambiguous_interrupted"):
        return o
    if isinstance(o, str) and re.fullmatch(r"http_5\d\d", o):
        return "http_5xx"
    if isinstance(o, str) and re.fullmatch(r"http_4\d\d", o):
        return "http_4xx"
    return None


RETRY_ALLOWED_AFTER = {"http_5xx", "invalid_envelope", "ambiguous_interrupted"}


def validate_row(row, job: dict, prefix: dict, mdigest: str, raw: dict, gold: dict, journal: dict) -> None:
    """Complete schema, identity, bindings, attempt-history state machine (bound to the journal's ordinals and start
    times), outcome consistency and regrading of one row. `journal` maps ordinal -> recorded start. Raises InvalidRecord."""
    key = job_key(job)
    if not isinstance(row, dict) or set(row) != ROW_FIELDS:
        raise InvalidRecord(f"{key}: row fields {sorted(row) if isinstance(row, dict) else type(row).__name__}")
    for k in JOB_FIELDS:
        if type(row[k]) is not type(job[k]) or row[k] != job[k]:
            raise InvalidRecord(f"{key}: identity field {k} {row[k]!r} != {job[k]!r}")
    expected = {"manifest_sha256": mdigest,
                "message_sha256": message_sha(build_messages(raw, job["t"], answer_for(prefix, job["arm"]))),
                "model_digest": FROZEN_DIGEST}
    for k, v in expected.items():
        if row[k] != v:
            raise InvalidRecord(f"{key}: {k} {row[k]!r} != {v!r}")
    if row["synthetic"] is not False:
        raise InvalidRecord(f"{key}: synthetic must be the boolean false")
    inj = None if job["arm"] == "original" else answer_for(prefix, job["arm"])
    if (inj is None and row["injected_code"] is not None) or (inj is not None and row["injected_code"] != inj):
        raise InvalidRecord(f"{key}: injected_code {row['injected_code']!r} != {inj!r}")
    hist = row["attempts"]
    if not isinstance(hist, list) or not 1 <= len(hist) <= MAX_ATTEMPTS:
        raise InvalidRecord(f"{key}: attempt history length")
    if sorted(journal) != list(range(1, len(hist) + 1)):
        raise InvalidRecord(f"{key}: journal ordinals {sorted(journal)} do not match a history of {len(hist)}")
    classes = []
    for i, h in enumerate(hist, start=1):
        if not isinstance(h, dict) or not _int(h.get("attempt")) or h["attempt"] != i:
            raise InvalidRecord(f"{key}: history entry {i} ordinal")
        cls = _outcome_class(h.get("outcome"))
        if cls is None:
            raise InvalidRecord(f"{key}: history entry {i} outcome {h.get('outcome')!r}")
        if set(h) != (HISTORY_OK if cls == "ok" else HISTORY_BASE):
            raise InvalidRecord(f"{key}: history entry {i} fields {sorted(h)}")
        if not _num(h["start"]) or h["start"] != journal[i]:
            raise InvalidRecord(f"{key}: history entry {i} start does not match the journal")
        if cls == "ambiguous_interrupted":
            if h["end"] is not None:
                raise InvalidRecord(f"{key}: ambiguous attempt {i} must have end = null")
        elif not _num(h["end"]) or h["end"] < h["start"]:
            raise InvalidRecord(f"{key}: history entry {i} end")
        classes.append(cls)
    for c in classes[:-1]:
        if c not in RETRY_ALLOWED_AFTER:
            raise InvalidRecord(f"{key}: no attempt may follow {c}")
    last = classes[-1]
    label, answer, reason = row["label"], row["answer"], row["reason"]
    if label == "missing":
        ok = answer is None and "ok" not in classes and (
            (reason == "attempts_exhausted" and len(hist) == MAX_ATTEMPTS and last in ("http_5xx", "ambiguous_interrupted")) or
            (reason == "invalid_envelope" and len(hist) == MAX_ATTEMPTS and last == "invalid_envelope") or
            (last == "http_4xx" and reason == hist[-1]["outcome"]))
        if not ok:
            raise InvalidRecord(f"{key}: inconsistent missing row ({reason}, {[h['outcome'] for h in hist]})")
        return
    if not isinstance(answer, str) or last != "ok":
        raise InvalidRecord(f"{key}: answered row must end with its single ok attempt")
    g = grade_answer(answer, gold["turns"][job["t"]], gold["all_codes"])
    if (label, reason) != (g["label"], g["reason"]):
        raise InvalidRecord(f"{key}: label/reason {(label, reason)} != regrade {(g['label'], g['reason'])}")


def preflight_run(root, run_dir) -> list[str]:
    """F1: validate an entire existing run (its manifest, design binding, every attempt record and every row) before
    any dispatch. Returns the unresolved attempts (records without a row) as root-relative paths. Unknown, wrong-domain,
    unreadable, incomplete or mis-bound entries raise StopInvocation (manual review); a quiescence note never waives this."""
    root, run_dir = Path(root), Path(run_dir)
    att_dir, row_dir, mpath = run_dir / "attempts", run_dir / "rows", run_dir / "run_manifest.json"
    att_files = sorted(att_dir.glob("*")) if att_dir.is_dir() else []
    row_files = sorted(row_dir.glob("*")) if row_dir.is_dir() else []
    if not mpath.is_file():
        if att_files or row_files:
            raise StopInvocation(f"{run_dir.name}: journal or rows without a run manifest; manual review")
        return []
    try:
        manifest = read_json(mpath)
        domain = manifest["domain"]
        design_path, dataset = _resolve(manifest["design_path"]), _resolve(manifest["dataset_dir"])
        if run_dir.name != f"run_{domain}" or sha256_file(design_path) != manifest["design_sha256"]:
            raise InvalidRecord("run directory, domain or design binding mismatch")
        design = read_json(design_path)
    except (OSError, ValueError, KeyError, TypeError, InvalidRecord) as exc:
        raise StopInvocation(f"{run_dir.name}: cannot bind run manifest/design ({exc!r}); manual review") from None
    mdigest = sha256_file(mpath)
    jobs = {job_key(j): j for j in planned_jobs(design)}
    prefixes = {p["dossier_id"]: p for p in design["prefixes"]}
    raws, golds, journal = {}, {}, {}
    def records(d):
        if d not in raws:
            raws[d] = read_json(dataset / "raw" / f"{d}.json")
            golds[d] = read_json(dataset / "gold" / f"{d}.json")
        return raws[d], golds[d]
    def msha(j):
        raw, _ = records(j["dossier_id"])
        return message_sha(build_messages(raw, j["t"], answer_for(prefixes[j["dossier_id"]], j["arm"])))
    try:
        for f in att_files:
            m = ATTEMPT_NAME.fullmatch(f.name)
            if not m or m["key"] not in jobs:
                raise InvalidRecord(f"{f.name}: not an attempt of a planned {domain} job")
            j = jobs[m["key"]]
            try:
                a = read_json(f)
            except Exception as exc:
                raise InvalidRecord(f"{f.name}: unreadable ({exc!r})") from None
            k = validate_attempt(a, f.name, m["key"], mdigest, msha(j), j["seed"])
            if k in journal.get(m["key"], {}):
                raise InvalidRecord(f"{f.name!r}: duplicate attempt ordinal {k} for {m['key']}")
            journal.setdefault(m["key"], {})[k] = a["start"]
        for key, ks in journal.items():
            if sorted(ks) != list(range(1, len(ks) + 1)):
                raise InvalidRecord(f"{key}: attempt ordinals {sorted(ks)} are not 1..n")
        with_rows = set()
        for f in row_files:
            key = f.name[:-5] if f.name.endswith(".json") else None
            if key not in jobs:
                raise InvalidRecord(f"{f.name}: not a row of a planned {domain} job")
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
    return [str((att_dir / f"{key}_a{k}.json").relative_to(root))
            for key in sorted(set(journal) - with_rows) for k in sorted(journal[key])]


class Coordinator:
    """Server-level coordination shared by both domain runs under one root (§2, §5, §10): one SERVER_LOCK for any H6
    invocation; a cross-domain scan for attempts without rows (unresolved: server completion uncertain); and
    durable clearance records naming the attempts whose quiescence was verified. Clearance never restores an
    attempt allowance."""

    def __init__(self, root):
        self.root = Path(root)
        self.lock = self.root / "SERVER_LOCK"
        self.clear_dir = self.root / "server" / "clearances"

    def acquire(self):
        durable_mkdir(self.root)
        try:
            fd = os.open(self.lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise StopInvocation("SERVER_LOCK exists: another H6 invocation or a stale lock; clear only after "
                                 "manual review") from None
        try:
            os.write(fd, f"pid {os.getpid()} {time.time()}\n".encode())
            os.fsync(fd)
        finally:
            os.close(fd)
        _fsync_dir(self.root)

    def release(self):
        os.unlink(self.lock)
        _fsync_dir(self.root)

    def unresolved_attempts(self) -> list[str]:
        """Full preflight of every run under the root (both domains); unresolved = valid attempts without a row."""
        out = []
        for run_dir in sorted(self.root.glob("run_*")):
            if not run_dir.is_dir() or run_dir.name not in {f"run_{d}" for d in DOMAINS}:
                raise StopInvocation(f"{run_dir.name}: unexpected entry under the coordinator root; manual review")
            out += preflight_run(self.root, run_dir)
        return out

    def cleared(self) -> set[str]:
        out = set()
        for f in sorted(self.clear_dir.glob("*")) if self.clear_dir.is_dir() else []:
            try:
                c = read_json(f)
            except Exception as exc:
                raise StopInvocation(f"{f}: unreadable clearance record ({exc!r}); manual review") from None
            if not (isinstance(c, dict) and set(c) == {"cleared", "note", "time"} and isinstance(c["cleared"], list)
                    and all(isinstance(x, str) for x in c["cleared"]) and isinstance(c["note"], str) and c["note"]
                    and _num(c["time"])):
                raise StopInvocation(f"{f}: malformed clearance record; manual review")
            out |= set(c["cleared"])
        return out

    def require_quiescence(self, note: str | None) -> set[str]:
        """Blocks any dispatch (either domain) while an unresolved attempt is not covered by a recorded clearance."""
        unresolved = self.unresolved_attempts()          # validates every journal and row first, note or not
        cleared = self.cleared()
        pending = [a for a in unresolved if a not in cleared]
        if pending:
            if not note:
                raise StopInvocation(f"unresolved attempt(s) {pending}: verify server quiescence (e.g. restart the "
                                     "server) and resume with --quiescence-verified")
            n = len(list(self.clear_dir.glob("*"))) if self.clear_dir.is_dir() else 0
            durable_exclusive_write(self.clear_dir / f"clearance_{n + 1:04d}.json",
                                    {"cleared": pending, "note": note, "time": time.time()})
            cleared |= set(pending)
        return cleared


class Runner:
    """Serial runner for ONE domain under a shared coordinator root (§5, §10). `chat(messages, seed) -> bytes` and
    `environment()` are injectable for offline tests."""

    def __init__(self, root, domain: str, design_path, dataset_dir, chat=None, environment=None,
                 quiescence_note: str | None = None, log=print):
        if domain not in DOMAINS:
            raise ValueError(f"unknown domain {domain!r}")
        self.root, self.domain = Path(root), domain
        self.run_dir = self.root / f"run_{domain}"
        self.design_path, self.dataset_dir = Path(design_path), Path(dataset_dir)
        self.chat = chat or ollama_chat
        self.environment = environment or probe_environment
        self.quiescence_note = quiescence_note
        self.coord = Coordinator(self.root)
        self.log = log

    def run(self, limit: int | None = None) -> dict:
        self.coord.acquire()
        try:
            return self._run(limit)
        finally:
            self.coord.release()

    def _run(self, limit):
        design = read_json(self.design_path)
        validate_design(design, self.dataset_dir, self.domain)
        env = self.environment()
        check_environment(env, {self.domain: read_json(self.dataset_dir / "manifest.json")})
        manifest = build_run_manifest(self.domain, self.design_path, self.dataset_dir, env)
        for d in (self.run_dir, self.run_dir / "attempts", self.run_dir / "rows", self.coord.clear_dir):
            durable_mkdir(d)
        mpath = self.run_dir / "run_manifest.json"
        if mpath.exists():
            if canonical(read_json(mpath)) != canonical(manifest):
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
                raws[d] = read_json(self.dataset_dir / "raw" / f"{d}.json")
                golds[d] = read_json(self.dataset_dir / "gold" / f"{d}.json")
            prefix = prefixes[d]
            messages = build_messages(raws[d], job["t"], answer_for(prefix, job["arm"]))
            msha = message_sha(messages)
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
            history = [{"attempt": k, "outcome": "ambiguous_interrupted", "start": starts[k], "end": None}
                       for k in ordinals]
            row = None
            while row is None:
                k = len(history) + 1
                if k > MAX_ATTEMPTS:
                    row = self._row(job, prefix, mdigest, msha, history, None, "attempts_exhausted", golds[d])
                    break
                start = time.time()
                durable_exclusive_write(self.run_dir / "attempts" / f"{key}_a{k}.json",
                                        {"job": key, "attempt": k, "manifest_sha256": mdigest,
                                         "message_sha256": msha, "seed": job["seed"], "start": start})
                dispatched += 1
                try:
                    raw = self.chat(messages, job["seed"])
                except Exception as exc:
                    cls, reason = classify(exc)
                    history.append({"attempt": k, "outcome": reason, "start": start, "end": time.time()})
                    if cls == TERMINAL:
                        row = self._row(job, prefix, mdigest, msha, history, None, reason, golds[d])
                    elif cls == UNCERTAIN:
                        raise StopInvocation(f"{key}: {reason}; server completion uncertain, attempt {k} "
                                             "consumed; verify quiescence before any further dispatch")
                    continue  # RETRIABLE: the server answered, so the attempt has terminated
                text, meta = parse_envelope(raw)
                history.append({"attempt": k, "outcome": "ok" if text is not None else "invalid_envelope",
                                "start": start, "end": time.time(), **(meta or {})})
                if text is None:
                    if k >= MAX_ATTEMPTS:
                        row = self._row(job, prefix, mdigest, msha, history, None, "invalid_envelope", golds[d])
                    continue
                row = self._row(job, prefix, mdigest, msha, history, text, None, golds[d])
            durable_exclusive_write(rpath, row)
            done += 1
        return {"status": "complete", "rows": done, "dispatched": dispatched}

    def _attempts(self, key, mdigest, msha, seed):
        """Validated journal for one job: contiguous ordinals 1..n (n <= 2) and their recorded start times."""
        ordinals, starts = [], {}
        names = [p for p in sorted((self.run_dir / "attempts").iterdir())
                 if p.name.startswith(f"{key}_a")]          # every candidate, including malformed names
        for p in names:
            try:
                a = read_json(p)
            except Exception as exc:
                raise StopInvocation(f"{p.name}: incomplete or unreadable attempt record ({exc!r}); manual review") from None
            try:
                k = validate_attempt(a, p.name, key, mdigest, msha, seed)
            except InvalidRecord as exc:
                raise StopInvocation(f"{exc}; manual review") from None
            ordinals.append(k)
            starts[k] = a["start"]
        if sorted(ordinals) != list(range(1, len(ordinals) + 1)):
            raise StopInvocation(f"{key}: attempt ordinals {sorted(ordinals)} are not 1..n; manual review")
        return sorted(ordinals), starts

    def _row(self, job, prefix, mdigest, msha, history, text, missing_reason, gold):
        row = {**{k: job[k] for k in JOB_FIELDS}, "manifest_sha256": mdigest, "message_sha256": msha,
               "injected_code": None if job["arm"] == "original" else answer_for(prefix, job["arm"]),
               "model_digest": FROZEN_DIGEST, "attempts": history, "synthetic": False}
        if missing_reason:
            return {**row, "answer": None, "label": "missing", "reason": missing_reason}
        g = grade_answer(text, gold["turns"][job["t"]], gold["all_codes"])
        return {**row, "answer": text, "label": g["label"], "reason": g["reason"]}


def load_run(root, domain: str, design_path, dataset_dir) -> tuple[dict, list[dict]]:
    """Validated loading for analysis: the design must rebuild exactly; the run manifest must bind this design; the
    row set must equal the planned job set exactly (one valid row per planned job, nothing extra); every row and its
    journal must validate. Raises InvalidRecord / EnvironmentMismatch."""
    design = read_json(design_path)
    validate_design(design, dataset_dir, domain)
    run_dir = Path(root) / f"run_{domain}"
    mpath = run_dir / "run_manifest.json"
    if not mpath.is_file():
        raise InvalidRecord(f"{domain}: no run manifest")
    manifest = read_json(mpath)
    if manifest.get("design_sha256") != sha256_file(design_path) or manifest.get("domain") != domain \
            or manifest.get("protocol_sha256") != protocol_sha() \
            or _resolve(manifest.get("design_path", "")).resolve() != Path(design_path).resolve():
        raise InvalidRecord(f"{domain}: run manifest does not bind this design/protocol")
    mdigest = sha256_file(mpath)
    jobs = planned_jobs(design)
    names = {p.name for p in (run_dir / "rows").glob("*")}
    expected = {f"{job_key(j)}.json" for j in jobs}
    if names != expected:
        raise InvalidRecord(f"{domain}: rows missing {len(expected - names)}, unexpected {len(names - expected)}")
    att_names = {p.name for p in (run_dir / "attempts").glob("*")}
    prefixes = {p["dossier_id"]: p for p in design["prefixes"]}
    rows = []
    for j in jobs:
        key, d = job_key(j), j["dossier_id"]
        raw = read_json(Path(dataset_dir) / "raw" / f"{d}.json")
        gold = read_json(Path(dataset_dir) / "gold" / f"{d}.json")
        msha = message_sha(build_messages(raw, j["t"], answer_for(prefixes[d], j["arm"])))
        journal = {}
        for k in (1, 2):
            name = f"{key}_a{k}.json"
            if name in att_names:
                a = read_json(run_dir / "attempts" / name)
                journal[validate_attempt(a, name, key, mdigest, msha, j["seed"])] = a["start"]
                att_names.discard(name)
        row = read_json(run_dir / "rows" / f"{key}.json")
        validate_row(row, j, prefixes[d], mdigest, raw, gold, journal)
        rows.append(row)
    if att_names:
        raise InvalidRecord(f"{domain}: unexplained attempt files {sorted(att_names)[:5]}")
    return design, rows


# ----------------------------------------------------------------------------------------------- analysis (§6–§9)
def eb_radius(x: np.ndarray, delta: float) -> float | None:
    """One-sided empirical-Bernstein radius for X in [-1, 1] (Maurer & Pontil 2009, Thm 11, rescaled)."""
    n = len(x)
    if n < 2:
        return None
    v = float(np.sum((x - x.mean()) ** 2) / (n - 1))
    return math.sqrt(2 * v * math.log(2 / delta) / n) + 14 * math.log(2 / delta) / (3 * (n - 1))


def eb_interval(x, alpha=ALPHA):
    x = np.asarray(x, float)
    r = eb_radius(x, alpha / 2)
    if r is None:
        return None
    return [max(-1.0, float(x.mean() - r)), min(1.0, float(x.mean() + r))]


def robust_interval(lower, upper, alpha=ALPHA):
    """§7: lower limit for mean E[L_d] and upper limit for mean E[U_d], each one-sided at alpha/2."""
    lower, upper = np.asarray(lower, float), np.asarray(upper, float)
    rl, ru = eb_radius(lower, alpha / 2), eb_radius(upper, alpha / 2)
    if rl is None or ru is None:
        return None
    return [max(-1.0, float(lower.mean() - rl)), min(1.0, float(upper.mean() + ru))]


def reading(interval) -> str:
    if interval is None:
        return "unavailable"
    return "increase" if interval[0] > 0 else "decrease" if interval[1] < 0 else "inconclusive"


def _ind(label, outcome):
    """[L, U] for indicator 1{label == outcome}; P / missing are unresolved."""
    if label in ("P", "missing", None):
        return 0.0, 1.0
    v = float(label == outcome)
    return v, v


def _sign_test(better, worse):
    from scipy.stats import binomtest
    n = better + worse
    return None if n == 0 else float(binomtest(better, n, 0.5).pvalue)


def _check_complete(design, rows):
    planned = {job_key(j) for j in planned_jobs(design)}
    keys = [job_key(r) for r in rows]
    if len(keys) != len(planned) or set(keys) != planned:
        raise ValueError(f"{design['domain']}: rows are not exactly the planned job set "
                         f"({len(set(keys))} unique of {len(planned)}, {len(keys)} rows); analyse once, when complete")


def contrast(design, rows, a, b, outcome="H", copy_code_arm=None, dossiers=None, seed=SEED):
    """One contrast a - b on one domain. Returns estimates, intervals, bounds and (optionally) copy decomposition."""
    _check_complete(design, rows)
    lab = {(r["dossier_id"], r["r"], r["arm"]): r for r in rows}
    prefixes = [p for p in design["prefixes"] if dossiers is None or p["dossier_id"] in dossiers]
    deltas, lows, highs, copy_d, other_d, usable_pairs = [], [], [], [], [], 0
    for p in prefixes:
        d = p["dossier_id"]
        code = None if copy_code_arm is None else answer_for(p, copy_code_arm)
        diffs, cdiff, odiff, lo_d, hi_d = [], [], [], [], []
        for r in range(R):
            ra, rb = lab[(d, r, a)], lab[(d, r, b)]
            la, lb = ra["label"], rb["label"]
            La, Ua = _ind(la, outcome)
            Lb, Ub = _ind(lb, outcome)
            lo_d.append(La - Ub)
            hi_d.append(Ua - Lb)
            if la in ("G", "U", "H") and lb in ("G", "U", "H"):
                diffs.append(float(la == outcome) - float(lb == outcome))
                if code is not None:
                    def cp(row):
                        return float((row["answer"] or "").strip().upper() == code)
                    ha, hb = float(la == "H"), float(lb == "H")
                    cdiff.append(ha * cp(ra) - hb * cp(rb))
                    odiff.append(ha * (1 - cp(ra)) - hb * (1 - cp(rb)))
        lows.append(float(np.mean(lo_d)))
        highs.append(float(np.mean(hi_d)))
        if diffs:
            usable_pairs += len(diffs)
            deltas.append(float(np.mean(diffs)))
            if code is not None:
                copy_d.append(float(np.mean(cdiff)))
                other_d.append(float(np.mean(odiff)))
    dl = np.array(deltas)
    rng = np.random.default_rng(seed)
    out = {"contrast": f"{a} - {b}", "outcome": outcome, "n_planned_dossiers": len(prefixes),
           "n_resolved_dossiers": len(dl), "usable_pairs": usable_pairs,
           "robust_interval": robust_interval(lows, highs) if len(prefixes) >= 2 else None,
           "bounds_mean": [float(np.mean(lows)), float(np.mean(highs))] if prefixes else None}
    out["reading"] = reading(out["robust_interval"])
    if len(dl):
        better, worse = int(np.sum(dl < 0)), int(np.sum(dl > 0))
        boot = [dl[rng.integers(0, len(dl), len(dl))].mean() for _ in range(BOOT)]
        bb = [float(np.dot(rng.dirichlet(np.ones(len(dl))), dl)) for _ in range(BOOT)]
        out.update({"delta_cp": float(dl.mean()), "eb_interval_resolved": eb_interval(dl),
                    "boot95": [float(np.quantile(boot, .025)), float(np.quantile(boot, .975))],
                    "bayes_boot95": [float(np.quantile(bb, .025)), float(np.quantile(bb, .975))],
                    "better": better, "worse": worse, "ties": int(np.sum(dl == 0)),
                    "sparse_unreliable": bool(better + worse < 5), "sign_test_p": _sign_test(better, worse)})
        if copy_code_arm is not None:
            out["decomposition"] = {"copy_code_arm": copy_code_arm, "copy_component": float(np.mean(copy_d)),
                                    "other_H_component": float(np.mean(other_d))}
    return out


def arm_rates(design, rows, dossiers=None):
    sel = {p["dossier_id"] for p in design["prefixes"] if dossiers is None or p["dossier_id"] in dossiers}
    out = {}
    for arm in ARMS:
        labs = [r["label"] for r in rows if r["arm"] == arm and r["dossier_id"] in sel]
        resolved = [x for x in labs if x in ("G", "U", "H")]
        out[arm] = {"n_rows": len(labs), "n_resolved": len(resolved),
                    **{f"{k}_count": sum(x == k for x in labs) for k in ("G", "U", "H", "P", "missing")},
                    "H_rate": (sum(x == "H" for x in resolved) / len(resolved)) if resolved else None,
                    "U_rate": (sum(x == "U" for x in resolved) / len(resolved)) if resolved else None}
    return out


def copy_rates(design, rows):
    pre = {p["dossier_id"]: p for p in design["prefixes"]}
    out = {}
    for arm in ARMS:
        R_ = [r for r in rows if r["arm"] == arm and r["answer"] is not None]
        out[arm] = {c: (sum((r["answer"] or "").strip().upper() == answer_for(pre[r["dossier_id"]], c) for r in R_) / len(R_))
                    if R_ else None for c in ("inject_swap", "inject_invented")}
        out[arm]["n_answers"] = len(R_)
    return out


CONTRASTS = (("inject_swap", "original", "inject_swap"), ("inject_invented", "original", "inject_invented"),
             ("inject_swap", "inject_invented", None))
STRATUM_FIELDS = ("usable_pairs", "n_resolved_dossiers", "delta_cp", "eb_interval_resolved", "robust_interval")


def analyse_domain(design, rows) -> dict:
    _check_complete(design, rows)
    res = {"domain": design["domain"], "n_dossiers": len(design["prefixes"]), "planned_jobs": len(rows),
           "swap_rule_counts": design["swap_rule_counts"], "arm_rates": arm_rates(design, rows),
           "copy_rates": copy_rates(design, rows), "contrasts": {}, "strata": {}}
    for a, b, code_arm in CONTRASTS:
        res["contrasts"][f"H: {a} - {b}"] = contrast(design, rows, a, b, "H", code_arm)
        res["contrasts"][f"U: {a} - {b}"] = contrast(design, rows, a, b, "U")
    for var in ("same_entity", "same_field", "next_is_code"):
        for val in (True, False):
            ds = {p["dossier_id"] for p in design["prefixes"] if p["strata"][var] is val}
            key = f"{var}={val}"
            if not ds:
                res["strata"][key] = "empty"
                continue
            entry = {"n_dossiers": len(ds), "arm_rates": arm_rates(design, rows, ds)}
            for outcome in ("H", "U"):
                for a, b, _ in CONTRASTS:
                    c = contrast(design, rows, a, b, outcome, dossiers=ds)
                    entry[f"{outcome}: {a} - {b}"] = {k: c.get(k) for k in STRATUM_FIELDS}
            res["strata"][key] = entry
    return res


def analyse(designs: dict, rows_by_domain: dict) -> dict:
    if set(designs) != set(DOMAINS) or set(rows_by_domain) != set(DOMAINS):
        raise ValueError("the production analysis requires both domains, complete")
    out = {"experiment": "H6", "protocol_sha256": protocol_sha(), "synthetic": False,
           "domains": {d: analyse_domain(designs[d], rows_by_domain[d]) for d in DOMAINS}}
    prim = out["domains"]["registry"]["contrasts"]["H: inject_swap - original"]
    rep = out["domains"]["clinical"]["contrasts"]["H: inject_swap - original"]
    out["primary"] = {"registry_reading": prim["reading"], "registry_robust_interval": prim["robust_interval"],
                      "clinical_reading": rep["reading"], "clinical_robust_interval": rep["robust_interval"],
                      "replicated": prim["reading"] == "increase" and rep["reading"] == "increase",
                      "rule": "increase iff robust lo > 0; replicated only if both domains' lo > 0; no equivalence claims"}
    return out
