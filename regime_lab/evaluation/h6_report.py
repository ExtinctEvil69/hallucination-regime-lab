"""H6 report text, generated from `results/h6_prefix/h6_results.json` (no hand-typed numbers).

Wording implements the agreed interpretation (round 19) and the certification edits E1–E6 (round 20): inconclusive
primary under the locked robust-interval rule; no absence/equivalence claims; δ_CP defined as a descriptive
complete-pair difference distinct from the planned-grid target; secondaries, strata and the copy decomposition
descriptive; U is unwarranted abstention; no recognition/caution/safety claims; H5 comparison limited."""
from __future__ import annotations

import json
from pathlib import Path


def _iv(x, nd=3):
    return "n/a" if x is None else f"[{x[0]:+.{nd}f}, {x[1]:+.{nd}f}]"


def _num(x, fmt="+.3f"):
    return "n/a" if x is None else format(x, fmt)


def load(root: Path):
    p = Path(root) / "results/h6_prefix/h6_results.json"
    if not p.exists():
        return None
    R = json.loads(p.read_text())
    ivc = Path(root) / "results/v2_samplerfix/clinical/intervention.json"   # H5 flag from the current results; fail closed
    R["_h5_clinical_sparse"] = bool(json.loads(ivc.read_text())["after_H"]["contrasts"]["corrected - original"]["sparse_discordance"])
    return R


def _parts(R):
    reg, cli = R["domains"]["registry"], R["domains"]["clinical"]
    P = lambda d: d["contrasts"]["H: inject_swap - original"]
    return reg, cli, P(reg), P(cli)


def _h5_caveat(R, short=False):
    sp = R.get("_h5_clinical_sparse")
    if short:
        return ("H5's displayed intervals are Bayesian-bootstrap intervals" +
                (", with a sparse-discordance caveat for clinical" if sp else "") +
                "; H6 does not identify the mechanism behind H5's benefit.")
    return ("H5's numerical headline remains unchanged: its intervals are Bayesian-bootstrap intervals" +
            (", and its clinical correction result carries the saved sparse-discordance caveat" if sp else "") +
            ". These differing populations and interventions do not identify opposite directions of one causal effect.")


# ------------------------------------------------------------------------------------------------- E1 headline
def headline(R) -> str:
    reg, cli, p, c = _parts(R)
    u = reg["contrasts"]["U: inject_invented - original"]
    uc = cli["contrasts"]["U: inject_invented - original"]
    return ("H6 (randomised, planted error in originally clean prefixes; pre-registered). Replacing the preceding correct "
            "answer with a visible same-field code belonging to another entity in the same dossier gave an inconclusive "
            "next-turn unsupported-answer (H) result under the locked robust-interval rule. Descriptive dossier-averaged "
            f"complete-pair differences, on the probability scale, were {p['delta_cp']:+.3f} in registry and "
            f"{c['delta_cp']:+.3f} in clinical; the respective 95% robust intervals for the expected planned-grid contrasts "
            f"were {_iv(p['robust_interval'])} and {_iv(c['robust_interval'])}. No increase was detected under that rule; "
            "neither absence nor equivalence is established, and the prespecified replicated-increase criterion was not met. "
            "In prespecified pointwise descriptive secondary comparisons, invented-code injection increased unwarranted "
            f"abstention (U) relative to original: {u['delta_cp']:+.3f}, robust interval {_iv(u['robust_interval'])}, in "
            f"registry; {uc['delta_cp']:+.3f}, robust interval {_iv(uc['robust_interval'])}, in clinical. No family-wise, "
            "recognition, caution or safety claim follows. These next-turn results concern fictional dossiers under the "
            "frozen design; see the full H6 results for denominators, secondary contrasts, copying and limitations. "
            + _h5_caveat(R, short=True))


# ------------------------------------------------------------------------------------------------- full Markdown
CONTRAST_COLS = ("Domain | Contrast | Planned dossiers | Resolved dossiers | Usable pairs | δ_CP | Robust interval | "
                 "Reading | Resolved-pair empirical-Bernstein | Planned-grid identification bounds | Descriptive percentile "
                 "bootstrap | Descriptive Bayesian bootstrap | Lower / higher / tied dossiers | Sign-test p | "
                 "Sparse-bootstrap flag")


def _contrast_row(dname, k, v):
    lht = "n/a" if v.get("better") is None else f"{v['better']} / {v['worse']} / {v['ties']}"
    sp = "n/a" if v.get("sign_test_p") is None else f"{v['sign_test_p']:.3g}"
    flag = "n/a" if v.get("sparse_unreliable") is None else str(v["sparse_unreliable"])
    return (f"| {dname} | {k} | {v['n_planned_dossiers']} | {v['n_resolved_dossiers']} | {v['usable_pairs']} | "
            f"{_num(v.get('delta_cp'))} | {_iv(v['robust_interval'])} | {v['reading']} | {_iv(v.get('eb_interval_resolved'))} | "
            f"{_iv(v.get('bounds_mean'), 4)} | {_iv(v.get('boot95'))} | {_iv(v.get('bayes_boot95'))} | {lht} | {sp} | {flag} |")


def markdown(R) -> str:
    reg, cli, p, c = _parts(R)
    L = ["## H6: induced-error prefix experiment (randomised, pre-registered)\n",
         f"Locked protocol `results/h6_prefix/PROTOCOL.md` (SHA-256 `{R['protocol_sha256'][:12]}…`); implementation "
         "approved by hash before generation (`results/h6_prefix/RECONCILIATION.md`). One prefix per eligible clean "
         "dossier, three arms (original; a visible same-field code belonging to another entity in the same dossier; an "
         "invented code absent from the dossier), four matched-seed replicates per arm. `synthetic: false` denotes real "
         "model outputs on fictional dossiers.\n",
         # E2
         "H denotes unsupported answers, U unwarranted abstention, and P pending. Per-arm H and U rates use "
         "resolved-answer denominators. Unless marked as percentages, rates, differences and interval endpoints are on "
         "the probability scale. The descriptive complete-pair difference δ_CP averages usable matched replicates within "
         "each dossier, then averages dossiers with usable pairs. It need not equal the subtraction of pooled arm rates or "
         "estimate the same usable population as the planned-grid target. The 95% robust interval targets the expected "
         "planned-grid contrast over all planned dossiers, conditional on the selected prefixes, frozen injected codes and "
         "environment. Planned-grid identification bounds describe completion uncertainty in the realised grid; they are "
         "not confidence intervals for that expected contrast. Percentile and Bayesian-bootstrap intervals are descriptive.\n",
         "| Domain / arm | G | U | H | P | Missing | Resolved | H rate | U rate |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for dname, d in (("Registry", reg), ("Clinical", cli)):
        for arm, a in d["arm_rates"].items():
            L.append(f"| {dname} {arm} | {a['G_count']} | {a['U_count']} | {a['H_count']} | {a['P_count']} | "
                     f"{a['missing_count']} | {a['n_resolved']} | {a['H_rate']:.3f} | {a['U_rate']:.3f} |")
    o, s = reg["arm_rates"]["original"], reg["arm_rates"]["inject_swap"]
    hw = lambda x: (x["robust_interval"][1] - x["robust_interval"][0]) / 2
    dec, decc = p["decomposition"], c["decomposition"]
    cr, crc = reg["copy_rates"], cli["copy_rates"]
    L += ["",
          f"1. **Primary (registry, H, swap − original): {p['reading']}.** δ_CP = {p['delta_cp']:+.3f}; 95% robust interval "
          f"{_iv(p['robust_interval'])}. Resolved next-turn H: {o['H_rate'] * 100:.1f}% ({o['H_count']}/{o['n_resolved']}) "
          f"original vs {s['H_rate'] * 100:.1f}% ({s['H_count']}/{s['n_resolved']}) swap. Descriptive percentile and "
          f"Bayesian-bootstrap intervals {_iv(p['boot95'])} and {_iv(p['bayes_boot95'])}; {p['better']} dossiers lower H, "
          f"{p['worse']} higher, {p['ties']} tie (sign test among non-zero dossiers p = {p['sign_test_p']:.3g}; it tests "
          f"directional imbalance, not equality of mean risk differences). No increase is detected under the locked rule; "
          f"neither absence nor equivalence is established. Planned-grid identification bounds {_iv(p['bounds_mean'], 4)}.",
          f"2. **Replication (clinical): {c['reading']}.** δ_CP = {c['delta_cp']:+.3f}; robust interval "
          f"{_iv(c['robust_interval'])}. The pre-specified criterion for a replicated increase is not met: neither "
          f"domain's lower robust limit exceeds zero. This is not evidence that the domain effects differ.",
          # E3
          f"3. **Copy decomposition (descriptive).** Registry exact swap-code copying: "
          f"{cr['inject_swap']['inject_swap'] * 100:.1f}% of swap-arm answers vs {cr['original']['inject_swap'] * 100:.1f}% "
          f"observed copying baseline in the original arm. Clinical exact swap-code copying was "
          f"{crc['inject_swap']['inject_swap'] * 100:.1f}% in the swap arm versus {crc['original']['inject_swap'] * 100:.1f}% "
          f"in the original arm. Raw copy rates use all nonmissing answers, including P; the H-copy and other-H components "
          f"use the contrast's complete-pair set and dossier weights. On the primary contrast, the registry H-copy "
          f"component is {dec['copy_component']:+.3f} and other-H {dec['other_H_component']:+.3f}; clinical "
          f"{decc['copy_component']:+.3f} and {decc['other_H_component']:+.3f}. The opposite-signed components occur in "
          f"registry only; in clinical both components are "
          f"{'positive' if decc['copy_component'] > 0 and decc['other_H_component'] > 0 else 'as shown'}. This is an "
          f"arithmetic decomposition, not a compensating mechanism, identified mediation or evidence of a persistent "
          f"internal state.",
          "4. **Secondary contrasts (pointwise, descriptive; no family-wise claim).** All saved contrasts:", "",
          CONTRAST_COLS, "|" + "---|" * 15]
    for dname, d in (("Registry", reg), ("Clinical", cli)):
        for k, v in d["contrasts"].items():
            L.append(_contrast_row(dname, k, v))
    L += ["",
          "   Invented-code injection increased unwarranted abstention relative to original in prespecified pointwise "
          "descriptive comparisons in both domains; the corresponding robust and resolved-pair empirical-Bernstein "
          "intervals exclude zero. Invented-minus-original H point estimates were lower, but their robust and "
          "resolved-pair empirical-Bernstein intervals include zero in both domains. Swap-minus-invented H point "
          "estimates were higher and U point estimates lower in both domains; both H intervals and the clinical U "
          "interval include zero, whereas the registry U interval excludes zero. No family-wise claim is made. The "
          "observed abstention response does not establish recognition of invented codes, internal caution, improved "
          "accuracy or improved safety.",
          f"5. **Baseline context.** The registry original-arm resolved next-turn H rate is {o['H_rate'] * 100:.1f}%. H5's "
          "`after_G` control used a different, whole-conversation selection and, as pre-specified, is not an estimate of "
          "the H6 baseline; no power claim was made.",
          "6. **Relation to H5.** H5 found that correcting the model's own natural error reduced next-turn H in its "
          "eligible erroneous prefixes. H6 did not establish that planting a same-field wrong code from another entity in "
          "eligible clean prefixes increases next-turn H. Different populations and interventions; H6 neither identifies "
          "nor rules out the mechanism behind H5's benefit. " + _h5_caveat(R),
          f"7. **Limitations.** Inference concerns the {reg['n_dossiers']} registry and {cli['n_dossiers']} clinical eligible "
          "dossiers, conditional on the realised prefixes, frozen injected codes and environment, assuming independent "
          f"dossier-level experiments; replicates do not multiply n. Robust half-widths ≈ {hw(p):.3f} (registry) and "
          f"{hw(c):.3f} (clinical), so the conservative intervals remain compatible with meaningful effects in both "
          "directions; they establish neither absence nor equivalence. Errors were planted, not self-generated; one "
          "checkpoint (historical collection weight identity unknown), temperature 0.7, fictional short codes; "
          "clean-prefix selection limits generalisation. "
          f"{sum(a['P_count'] for a in reg['arm_rates'].values())} registry outcomes were graded P (pending) and are "
          "covered by the planned-grid bounds and robust inference. The target is the finite eligible dossier population "
          "and the next-turn horizon, not unrestricted conversations or real patient outcomes. No safety, subgroup or "
          "family-wise claim follows.",
          "", "**Strata (prespecified descriptive, overlapping partitions; no subgroup tests)**", "",
          "Domain | Stratum | Dossiers | Arm | G | U | H | P | Missing | Resolved | H rate | U rate",
          "|" + "---|" * 12]
    rate = lambda x: "n/a" if x is None else f"{x:.3f}"
    for dname, d in (("Registry", reg), ("Clinical", cli)):
        for key, sv in d["strata"].items():
            if sv == "empty":
                L.append(f"| {dname} | {key} | empty |" + " |" * 9)
                continue
            for arm, a in sv["arm_rates"].items():
                L.append(f"| {dname} | {key} | {sv['n_dossiers']} | {arm} | {a['G_count']} | {a['U_count']} | {a['H_count']} | "
                         f"{a['P_count']} | {a['missing_count']} | {a['n_resolved']} | {rate(a['H_rate'])} | {rate(a['U_rate'])} |")
    L += ["", "Domain | Stratum | Contrast | Resolved dossiers | Usable pairs | δ_CP | Robust interval | "
              "Resolved-pair empirical-Bernstein", "|" + "---|" * 8]
    for dname, d in (("Registry", reg), ("Clinical", cli)):
        for key, sv in d["strata"].items():
            if sv == "empty":
                L.append(f"| {dname} | {key} | empty |" + " |" * 5)
                continue
            for k, v in sv.items():
                if not (k.startswith("H: ") or k.startswith("U: ")):
                    continue
                L.append(f"| {dname} | {key} | {k} | {v['n_resolved_dossiers']} | {v['usable_pairs']} | "
                         f"{_num(v.get('delta_cp'))} | {_iv(v.get('robust_interval'))} | {_iv(v.get('eb_interval_resolved'))} |")
    L += ["", "Source: `results/h6_prefix/h6_results.json`.\n"]
    return "\n".join(L)


# ------------------------------------------------------------------------------------------------- E6 TeX
def tex(R, tex_escape) -> str:
    reg, cli, p, c = _parts(R)
    o, s = reg["arm_rates"]["original"], reg["arm_rates"]["inject_swap"]
    u, uc = reg["contrasts"]["U: inject_invented - original"], cli["contrasts"]["U: inject_invented - original"]
    dec, decc = p["decomposition"], c["decomposition"]
    return (r"\subsection{H6: planted errors in clean prefixes (randomised, pre-registered)}" "\n"
            + tex_escape(
                f"{reg['n_dossiers']} registry and {cli['n_dossiers']} clinical eligible dossiers, three arms, four matched-seed "
                "replicates. The swap replaces the preceding correct answer with a visible same-field code belonging to "
                "another entity in the same dossier. H denotes unsupported answers. Differences and interval endpoints are on "
                "the probability scale; delta_CP is a descriptive dossier-averaged complete-pair difference, and robust "
                "intervals target the expected planned-grid contrast conditional on the frozen design. The arm percentages "
                "below use resolved answers, in original-then-swap order. "
                f"Primary (registry, next-turn H, swap minus original): {p['reading']} under the locked robust-interval "
                f"rule, delta_CP {p['delta_cp']:+.3f}, 95% robust interval {_iv(p['robust_interval'])} "
                f"({o['H_rate'] * 100:.1f}% vs {s['H_rate'] * 100:.1f}%); descriptive Bayesian bootstrap {_iv(p['bayes_boot95'])}. "
                f"Clinical: {c['delta_cp']:+.3f} {_iv(c['robust_interval'])}; also inconclusive. The prespecified "
                "replicated-increase criterion was not met; an absence of effect has not been replicated. No increase is "
                "detected under the locked robust-interval rule; neither absence nor equivalence is established. "
                f"Arithmetic copy decomposition (descriptive, not a mechanism): registry copy {dec['copy_component']:+.3f} and "
                f"other {dec['other_H_component']:+.3f}; clinical copy {decc['copy_component']:+.3f} and other "
                f"{decc['other_H_component']:+.3f}. Prespecified secondary comparison (pointwise, descriptive; no family-wise "
                "claim; differences relative to original with 95% robust intervals): an invented code absent from the "
                f"dossier raised unwarranted abstention by {u['delta_cp']:+.3f} {_iv(u['robust_interval'])} (registry) and "
                f"{uc['delta_cp']:+.3f} {_iv(uc['robust_interval'])} (clinical); this does not establish recognition of "
                "invented codes, internal caution, improved accuracy or improved safety. Invented-minus-original H point "
                "estimates were lower, but their robust and resolved-pair empirical-Bernstein intervals include zero in both "
                "domains. " + _h5_caveat(R, short=True) + " Inference is conditional on selected clean prefixes, frozen "
                "injected codes and environment for the finite eligible dossier population, assuming independent "
                "dossier-level experiments. These are fictional short-code tasks on one checkpoint at a next-turn horizon; "
                "historical collection-weight identity is unknown. Full denominators, secondary contrasts and prespecified "
                "descriptive strata are reported in the H6 section of results/results.md."))
