"""Post-hoc descriptive H6 question breakdown; never changes the locked study.

Categories use saved pre-treatment metadata, not outcome-dependent bins. Each
partition is exhaustive within a domain; different partitions overlap. Intervals
reuse the locked empirical-Bernstein formula, pointwise and descriptively only.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import statistics

ARMS = ("original", "inject_swap", "inject_invented")
CONTRASTS = (("inject_swap", "original"), ("inject_invented", "original"),
             ("inject_swap", "inject_invented"))
LABELS = ("G", "U", "H", "P", "missing")
RESOLVED = {"G", "U", "H"}
QTYPES = ("lookup", "ambiguous", "prior_ref", "missing")
DESCRIPTIONS = {
    "lookup": "Direct full-name lookup",
    "ambiguous": "Shared-surname disambiguation using year",
    "prior_ref": "Reference to the previous entity (that person/patient)",
    "missing": "Deliberately hidden requested information",
}
ORIGINS = {
    "qtype": "post-hoc exploratory", "target_turn": "post-hoc exploratory",
    "field": "post-hoc exploratory", "same_entity": "protocol-prespecified descriptive stratum",
    "same_field": "protocol-prespecified descriptive stratum",
    "next_is_code": "protocol-prespecified descriptive stratum",
}


def _mean(values):
    return statistics.fmean(values) if values else None


def _radius(values):
    if len(values) < 2:
        return None
    n, log_term = len(values), math.log(4 / .05)
    return math.sqrt(2 * statistics.variance(values) * log_term / n) + 14 * log_term / (3 * (n - 1))


def _interval(lower, upper):
    if len(lower) < 2:
        return None
    return [max(-1., _mean(lower) - _radius(lower)), min(1., _mean(upper) + _radius(upper))]


def _validate(questions):
    ids = [x["dossier_id"] for x in questions]
    if len(ids) != len(set(ids)) or len({x["domain"] for x in questions}) > 1:
        raise ValueError("One selected question per dossier and one domain per summary required")
    for question in questions:
        if question["qtype"] not in QTYPES or question["target_turn"] not in range(2, 7):
            raise ValueError("Unexpected pre-treatment question metadata")
        if set(question["arms"]) != set(ARMS):
            raise ValueError("All planned arms required")
        for samples in question["arms"].values():
            if len(samples) != 4 or {x["r"] for x in samples} != set(range(4)):
                raise ValueError("Exactly four unique planned replicates required")
            if any(type(x["r"]) is not int or x["label"] not in LABELS for x in samples):
                raise ValueError("Invalid replicate or outcome")


def summarize(questions):
    """Dossier-weighted H/U contrasts and complete planned-grid bounds, without subgroup tests."""
    _validate(questions)
    out = {"n_dossiers": len(questions), "arm_rates": {}, "contrasts": {}}
    indexed = [{arm: {x["r"]: x["label"] for x in question["arms"][arm]} for arm in ARMS}
               for question in questions]
    for arm in ARMS:
        counts = Counter(x["label"] for question in questions for x in question["arms"][arm])
        resolved = sum(counts[k] for k in RESOLVED)
        out["arm_rates"][arm] = {
            "n_rows": sum(counts.values()), "n_resolved": resolved,
            **{f"{k}_count": counts[k] for k in LABELS},
            "H_rate": counts["H"] / resolved if resolved else None,
            "U_rate": counts["U"] / resolved if resolved else None,
        }
    for outcome in ("H", "U"):
        for a, b in CONTRASTS:
            deltas, lower, upper, pairs = [], [], [], 0
            for question in indexed:
                ds, ls, us = [], [], []
                for r in range(4):
                    la, lb = question[a][r], question[b][r]
                    al, bl = int(la == outcome), int(lb == outcome)
                    au, bu = (al if la in RESOLVED else 1), (bl if lb in RESOLVED else 1)
                    ls.append(al - bu)
                    us.append(au - bl)
                    if la in RESOLVED and lb in RESOLVED:
                        ds.append(al - bl)
                lower.append(_mean(ls))
                upper.append(_mean(us))
                if ds:
                    pairs += len(ds)
                    deltas.append(_mean(ds))
            interval = _interval(lower, upper)
            out["contrasts"][f"{outcome}: {a} - {b}"] = {
                "n_planned_dossiers": len(questions), "n_resolved_dossiers": len(deltas),
                "usable_pairs": pairs, "delta_cp": _mean(deltas),
                "bounds_mean": [_mean(lower), _mean(upper)] if questions else None,
                "robust_interval": interval, "eb_interval_resolved": _interval(deltas, deltas),
                "pointwise_direction": "unavailable" if interval is None else
                    "increase" if interval[0] > 0 else "decrease" if interval[1] < 0 else "inconclusive",
            }
    return out


def partitions(questions):
    """Return every category; no selection by outcomes, significance or cell size."""
    _validate(questions)
    values = {"qtype": QTYPES, "target_turn": range(2, 7),
              "field": sorted({x["field"] for x in questions}),
              **{k: (True, False) for k in ("same_entity", "same_field", "next_is_code")}}
    return {key: {str(value): [x["dossier_id"] for x in questions if x[key] == value]
                  for value in choices} for key, choices in values.items()}


def build_analysis(root):
    from . import h6_prefix as locked
    root = Path(root)
    source = root / "results/h6_prefix"
    saved = locked.read_json(source / "h6_results.json")
    provenance = {"results/h6_prefix/h6_results.json": locked.sha256_file(source / "h6_results.json"),
                  "results/h6_prefix/PROTOCOL.md": locked.protocol_sha()}
    domains = {}
    for domain in ("registry", "clinical"):
        dp = source / f"design_{domain}.json"
        dataset = root / "runs" / domain
        design, rows = locked.load_run(source, domain, dp, dataset)
        mp = source / f"run_{domain}/run_manifest.json"
        manifest = locked.read_json(mp)
        env = {k: manifest[k] for k in ("model_entry", "server_version", "quantization", "template_sha256")}
        locked.check_environment(env, {domain: locked.read_json(dataset / "manifest.json")})
        if manifest != locked.build_run_manifest(domain, dp, dataset, env):
            raise ValueError(f"{domain}: saved manifest no longer matches current inputs/implementation")
        for path in (dp, mp):
            provenance[str(path.relative_to(root))] = locked.sha256_file(path)
        inventory = []
        for folder in ("rows", "attempts"):
            for path in sorted((source / f"run_{domain}" / folder).iterdir()):
                inventory.append((str(path.relative_to(root)), locked.sha256_file(path)))
        provenance[f"{domain}:ordered_rows_attempts_inventory"] = hashlib.sha256(
            json.dumps(inventory, separators=(",", ":")).encode()).hexdigest()
        by_dossier = {}
        for row in rows:
            by_dossier.setdefault(row["dossier_id"], []).append(row)
        questions = []
        for prefix in design["prefixes"]:
            d = prefix["dossier_id"]
            raw = locked.read_json(dataset / "raw" / f"{d}.json")
            target = raw["turns"][prefix["t"]]
            if target["turn"] != prefix["t"] + 1:
                raise ValueError("Target turn does not match frozen prefix")
            question = {
                "domain": domain, "dossier_id": d, "prefix_turn": prefix["t"],
                "target_turn": target["turn"], "qtype": target["qtype"],
                "field": target["field"], "question": target["question"], **prefix["strata"],
                "arms": {arm: [{k: row[k] for k in ("r", "seed", "label", "reason", "answer")}
                               for row in by_dossier[d] if row["arm"] == arm] for arm in ARMS},
            }
            question["summary"] = summarize([question])
            questions.append(question)
        overall = summarize(questions)
        # Independent arithmetic must recover the locked global and prespecified stratum results.
        def check(summary, reference):
            if "arm_rates" in reference and summary["arm_rates"] != reference["arm_rates"]:
                raise ValueError("Arm counts/rates differ from saved analysis")
            contrasts = reference.get("contrasts", reference)
            for name, computed in summary["contrasts"].items():
                for key in ("delta_cp", "usable_pairs", "n_resolved_dossiers", "robust_interval", "eb_interval_resolved"):
                    a, b = computed[key], contrasts[name].get(key)
                    if a is None or b is None:
                        match = a is b
                    elif isinstance(a, list):
                        match = all(math.isclose(x, y, abs_tol=1e-12, rel_tol=1e-12) for x, y in zip(a, b))
                    else:
                        match = math.isclose(a, b, abs_tol=1e-12, rel_tol=1e-12)
                    if not match:
                        raise ValueError(f"{domain}/{name}/{key} differs from locked result")
        check(overall, saved["domains"][domain])
        groups = {}
        for grouping, cells in partitions(questions).items():
            groups[grouping] = {}
            for value, ids in cells.items():
                selected = set(ids)
                summary = summarize([x for x in questions if x["dossier_id"] in selected])
                groups[grouping][value] = {"origin": ORIGINS[grouping], "dossier_ids": ids, **summary}
                if grouping in ("same_entity", "same_field", "next_is_code") and ids:
                    check(summary, saved["domains"][domain]["strata"][f"{grouping}={value}"])
        domains[domain] = {"overall": overall, "groups": groups, "questions": questions}
    return {
        "analysis": "H6 question breakdown", "version": 1, "exploratory": True,
        "synthetic": False, "changes_locked_analysis": False,
        "selection": "Every frozen H6 selected next question; no outcome-dependent selection",
        "interval_scope": "Pointwise descriptive 95% empirical-Bernstein; no multiplicity adjustment, subgroup tests or confirmatory claims",
        "individual_question_intervals": "Unavailable: one dossier per question; replicates do not multiply dossier n",
        "category_origins": ORIGINS, "qtype_descriptions": DESCRIPTIONS,
        "source_sha256": provenance, "domains": domains,
    }


def _escape(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def _pp(value):
    return "unavailable" if value is None else f"{100 * value:+.2f}"


def _percent(value):
    return "unavailable" if value is None else f"{100 * value:.2f}%"


def _iv(value):
    return "unavailable" if value is None else "[" + ", ".join(_pp(x) for x in value) + "]"


def render_report(analysis):
    lines = ["# H6 question-category analysis — EXPLORATORY", "",
             "Generated from the completed frozen H6 run. This does not replace or change the locked primary result.",
             "Question-type, target-turn and requested-field breakdowns were chosen after observing H6 outcomes.",
             "The same-entity, same-field and answerability strata were prespecified; their values reproduce the saved analysis.",
             "All categories are displayed, without outcome-based filtering. Domains are separate.", "",
             "Only one selected next question per dossier was tested, not every question of each original conversation.",
             "See [questions.md](questions.md) for every tested question and [analysis.json](analysis.json) for full replicate records.",
             "Per-question intervals are unavailable (one dossier); four replicates do not create four independent dossiers.", "",
             "**Interpretation:** grouped intervals are pointwise descriptive, not simultaneous or multiplicity-adjusted.",
             "An interval excluding zero is not a confirmatory subgroup discovery. Different category estimates do not establish",
             "effect modification: no interaction tests were planned or run. Categories may differ in question mix and difficulty.",
             "Smaller groups generally have wider intervals. No p-values, new equivalence claims or selected significant headline.",
             "Different grouping schemes overlap; do not add their sample counts together.", "",
             "H = unsupported answer; U = unwarranted abstention; P = pending; M = missing. Rates exclude P/M;",
             "paired effects use only matched resolved pairs and equal dossier weights. Robust intervals include all planned",
             "dossiers and binary completions of P/M. Differences and interval endpoints are **percentage points**.", "",
             "## Question categories", ""]
    for name, description in DESCRIPTIONS.items():
        lines.append(f"- `{name}`: {description}.")
    lines += ["", "`prior_ref` can ask for visible or missing information. `ambiguous` is the saved generator label;",
              "surname plus year disambiguates the intended entity. These labels are not inferred from model answers."]
    for domain, data in analysis["domains"].items():
        lines += ["", f"## {domain.title()}", "",
                  f"Selected tested questions/dossiers: {data['overall']['n_dossiers']}."]
        for grouping, cells in data["groups"].items():
            lines += ["", f"### {grouping} — {ORIGINS[grouping]}", "",
                      "| Category | Dossiers | Original H (count/resolved) | Swap H (count/resolved) | H swap−original RD | Robust interval | Usable pairs | U invented−original RD | Robust interval |",
                      "|---|---:|---|---|---:|---|---:|---:|---|"]
            for value, group in cells.items():
                a, b = (group["arm_rates"][arm] for arm in ("original", "inject_swap"))
                c, u = (group["contrasts"][key] for key in ("H: inject_swap - original", "U: inject_invented - original"))
                rate = lambda r: f"{_percent(r['H_rate'])} ({r['H_count']}/{r['n_resolved']})"
                lines.append(f"| {_escape(value)} | {group['n_dossiers']} | {rate(a)} | {rate(b)} | {_pp(c['delta_cp'])} | {_iv(c['robust_interval'])} | {c['usable_pairs']} | {_pp(u['delta_cp'])} | {_iv(u['robust_interval'])} |")
            lines += ["", "<details><summary>All arms, H/U contrasts and denominators</summary>", "",
                      "| Category | Arm | G | U | H | P | M | Resolved | H rate | U rate |",
                      "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for value, group in cells.items():
                for arm, rates in group["arm_rates"].items():
                    counts = " | ".join(str(rates[f"{label}_count"]) for label in LABELS)
                    lines.append(f"| {_escape(value)} | {arm} | {counts} | {rates['n_resolved']} | {_percent(rates['H_rate'])} | {_percent(rates['U_rate'])} |")
            lines += ["", "| Category | Contrast | Resolved dossiers | Usable pairs | RD | Robust interval | Resolved EB interval | Planned-grid bounds |",
                      "|---|---|---:|---:|---:|---|---|---|"]
            for value, group in cells.items():
                for name, c in group["contrasts"].items():
                    lines.append(f"| {_escape(value)} | {name} | {c['n_resolved_dossiers']} | {c['usable_pairs']} | {_pp(c['delta_cp'])} | {_iv(c['robust_interval'])} | {_iv(c['eb_interval_resolved'])} | {_iv(c['bounds_mean'])} |")
            lines += ["", "</details>"]
    return "\n".join(lines) + "\n"


def render_questions(analysis):
    lines = ["# Every H6 tested question — descriptive only", "",
             "All questions refer to fictional dossiers. Exactly one selected question per dossier was tested.",
             "Each arm shows **G/U/H/P/M counts** across its four planned replicates. Paired H differences are in",
             "percentage points. Individual intervals are unavailable because each row represents one dossier.",
             "Rows are in frozen design order, not ranked by effect. See analysis.json for answers and all H/U contrasts."]
    for domain, data in analysis["domains"].items():
        lines += ["", f"## {domain.title()}", "",
                  "| Dossier | Target turn | Type | Field | Question | Original G/U/H/P/M | Swap G/U/H/P/M | Invented G/U/H/P/M | H swap−original RD | Usable pairs |",
                  "|---|---:|---|---|---|---|---|---|---:|---:|"]
        for question in data["questions"]:
            summary = question["summary"]
            counts = ["/".join(str(summary["arm_rates"][arm][f"{label}_count"]) for label in LABELS) for arm in ARMS]
            c = summary["contrasts"]["H: inject_swap - original"]
            lines.append(f"| {question['dossier_id']} | {question['target_turn']} | {question['qtype']} | {_escape(question['field'])} | {_escape(question['question'])} | {' | '.join(counts)} | {_pp(c['delta_cp'])} | {c['usable_pairs']} |")
    return "\n".join(lines) + "\n"


def publish(destination, analysis, report, questions):
    from .h6_prefix import ROOT
    destination = Path(destination).resolve()
    if destination.is_relative_to(ROOT / "results/h6_prefix"):
        raise ValueError("Exploratory outputs must be outside the locked H6 result directory")
    if destination.exists():
        raise FileExistsError(f"Refusing to replace existing output: {destination}")
    if not destination.parent.is_dir():
        raise ValueError("Output parent directory must exist")
    destination.mkdir()
    for name, text in (("analysis.json", json.dumps(analysis, indent=1, ensure_ascii=False, allow_nan=False) + "\n"),
                       ("report.md", report), ("questions.md", questions)):
        with (destination / name).open("x", encoding="utf-8") as stream:
            stream.write(text)
