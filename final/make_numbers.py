"""Generate every number quoted in the final report and deck from saved artifacts.

Writes final/numbers.json (for the deck) and draft1/numbers.tex (LaTeX macros). Nothing is typed by hand.
"""
import glob
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results" / "v2_samplerfix"
OLD = ROOT / "results"
rj = lambda p: json.loads(Path(p).read_text())

N = {}
for dom in ("registry", "clinical"):
    c, reasons, ons = Counter(), Counter(), 0
    for p in glob.glob(str(ROOT / f"runs/{dom}/grades/*.json")):
        labs = rj(p)["labels"]
        c.update(l["label"] for l in labs); reasons.update(l["reason"] for l in labs)
        ons += any(l["label"] == "H" for l in labs)
    tot = sum(c.values())
    N[f"data_{dom}"] = {"dossiers": len(glob.glob(str(ROOT / f"runs/{dom}/grades/*.json"))), "turns": tot,
              "G": c["G"], "U": c["U"], "H": c["H"], "P": c["P"], "Hpct": 100 * c["H"] / tot, "Gpct": 100 * c["G"] / tot,
              "Upct": 100 * c["U"] / tot, "onset_dossiers": ons,
              "wrong_entity": reasons["wrong_entity_or_field"], "missing_row_code": reasons["unsupported_assertion:other_dossier_code"]
              + reasons["unsupported_assertion:hidden_code"] + reasons["unsupported_assertion:invented_code"],
              "invented": reasons["invented_code"]}
pil = {}
for d in ("pilot_v1_registry", "pilot_v2_registry", "pilot_v2_clinical"):
    labs = [l["label"] for p in glob.glob(str(ROOT / f"runs/{d}/grades/*.json")) for l in rj(p)["labels"]]
    pil[d] = 100 * labs.count("H") / max(1, len(labs))
N["pilot"] = pil

import sys as _s; _s.path.insert(0, str(ROOT))
from regime_lab.util import load_report
R = {k: load_report(RES / k) for k in ("registry", "registry_exploratory", "clinical", "clinical_exploratory")}
O = {k: rj(OLD / f"{k}/report.json") for k in R}
for k, r in R.items():
    pr = r["paired_onset_auroc"]
    N[k] = {"primary": pr["M2_em_filter - M1_static"], "m4_minus_static": pr["M4_cov_bayes_filter - M1_static"],
            "auroc": {m: {"est": v["auroc"], "lo": v["auroc_ci"][0], "hi": v["auroc_ci"][1]} for m, v in r["detection_onset"].items()},
            "onsets": r["onset_test"]["onsets"], "risk_set": r["onset_test"]["risk_set_turns"],
            "conv": {m: {"rhat": v["max_rhat"], "ess": v["min_ess_bulk"], "ok": v["converged"]} for m, v in r["diagnostics"].items()},
            "conv_pre": {m: {"rhat": v["max_rhat"], "ess": v["min_ess_bulk"]} for m, v in O[k]["diagnostics"].items()},
            "factor": {nm: v["enter_H_from_G"] for nm, v in r["factor_contrasts"].items()},
            "h2": r["persistence_H2"], "brier": r["forecast_paired_brier"],
            "forecast": {m: v["brier"] for m, v in r["forecast_next_turn"].items()},
            "within": rj(RES / f"{k}/persistence_within_dossier.json")}
for k in ("registry", "clinical"):
    iv = rj(RES / f"{k}/intervention.json")["after_H"]
    N[k]["iv"] = {"n": iv["n_prefixes"], "arms": iv["arms"], "corr": iv["contrasts"]["corrected - original"],
                  "regr": iv["contrasts"]["reground - original"]}
    ivg = rj(RES / f"{k}/intervention.json").get("after_G")
    if ivg:
        N[k]["iv_clean"] = ivg["contrasts"]["reground - original"]
g = rj(RES / "usecase/guard_summary.json")
N["guard"] = {"unguarded": g["unguarded"], "guarded": g["guarded"], "monitor": g["monitor_only_on_unguarded"],
              "paired": g["paired_H_rate_difference_guarded_minus_unguarded"], "thr": g["alarm_threshold"],
              "val_thr": g.get("validation_frozen_alarm_threshold"), "dossiers": g["dossiers"]}
a = rj(RES / "adversarial/attacks.json")["conditions"]
N["attacks"] = a
S1, S0 = rj(RES / "simulation/simulation_summary.json"), rj(OLD / "simulation/simulation_summary.json")
N["sbc"] = {"post": {k: S1["sbc"][k]["chi2_p"] for k in ("trace_A", "max_mu0", "sum_pi_sq")},
            "pre": {k: S0["sbc"][k]["chi2_p"] for k in ("trace_A", "max_mu0", "sum_pi_sq")},
            "cov_pre": S0["scenarios"]["independent"]["A_coverage95"], "cov_post": S1["scenarios"]["independent"]["A_coverage95"],
            "scen": {k: {kk: v.get(kk) for kk in ("onset_auroc_filter", "onset_auroc_static", "A_coverage95", "excludes_zero")}
                     for k, v in S1["scenarios"].items()}}
st = rj(OLD / "adversarial/starter.json")
N["starter"] = {r["id"]: {k: v for k, v in r.items() if k in ("false_stop_rate", "max_rhat_A", "min_ess_bulk_A", "pass")} for r in st}
(Path(__file__).parent / "numbers.json").write_text(json.dumps(N, indent=1, default=float))

# ---------------- LaTeX macros
def f(x, d=3, sign=False):
    return ("{:+." + str(d) + "f}").format(x) if sign else ("{:." + str(d) + "f}").format(x)
ci = lambda v, d=3: f"{f(v['estimate'], d, True)}\\,[{f(v['lo'], d, True)},\\,{f(v['hi'], d, True)}]"
M = {}
for dom, tag in (("registry", "Reg"), ("clinical", "Clin")):
    n = N[f"data_{dom}"]
    M[f"N{tag}Dossiers"] = n["dossiers"]; M[f"N{tag}Turns"] = n["turns"]; M[f"N{tag}H"] = n["H"]; M[f"N{tag}U"] = n["U"]
    M[f"N{tag}G"] = n["G"]; M[f"{tag}Hpct"] = f(n["Hpct"], 1); M[f"{tag}Gpct"] = f(n["Gpct"], 1); M[f"{tag}Upct"] = f(n["Upct"], 1)
    M[f"N{tag}Onset"] = n["onset_dossiers"]; M[f"N{tag}Wrong"] = n["wrong_entity"]; M[f"N{tag}MissCode"] = n["missing_row_code"]
    M[f"N{tag}Invented"] = n["invented"]
M["PilotVone"] = f(pil["pilot_v1_registry"], 1); M["PilotVtwo"] = f(pil["pilot_v2_registry"], 1)
for k, tag in (("registry", "RegL"), ("registry_exploratory", "RegX"), ("clinical", "ClinL"), ("clinical_exploratory", "ClinX")):
    n = N[k]
    M[f"Prim{tag}"] = ci(n["primary"]); M[f"Onsets{tag}"] = n["onsets"]
    for m, mt in (("M0_single_feature", "Mzero"), ("M1_static", "Mone"), ("M2_em_filter", "Mtwo"), ("M3_bayes_filter", "Mthree"),
                  ("M4_cov_bayes_filter", "Mfour")):
        v = n["auroc"][m]; M[f"Auc{mt}{tag}"] = f"{f(v['est'])}\\,[{f(v['lo'])},\\,{f(v['hi'])}]"
    for m in ("M3", "M4"):
        mm = "Mthree" if m == "M3" else "Mfour"
        M[f"Rhat{mm}{tag}"] = f(n["conv"][m]["rhat"]); M[f"Ess{mm}{tag}"] = f(n["conv"][m]["ess"], 0)
        M[f"RhatPre{mm}{tag}"] = f(n["conv_pre"][m]["rhat"]); M[f"EssPre{mm}{tag}"] = f(n["conv_pre"][m]["ess"], 0)
    e, am = n["factor"]["evidence"], n["factor"]["ambiguity"]
    M[f"Evid{tag}"] = f"{f(e['median'], 3, True)}\\,[{f(e['lo'], 3, True)},\\,{f(e['hi'], 3, True)}]"
    M[f"Amb{tag}"] = f"{f(am['median'], 3, True)}\\,[{f(am['lo'], 3, True)},\\,{f(am['hi'], 3, True)}]"; M[f"AmbP{tag}"] = f(am["p_gt0"], 2)
    M[f"HtwoP{tag}"] = f(n["h2"]["p_value"], 4); M[f"HtwoObs{tag}"] = n["h2"]["HH_observed"]; M[f"HtwoNull{tag}"] = f(n["h2"]["HH_null_mean"], 1)
    M[f"WithinP{tag}"] = f(n["within"]["p_value_upper"], 3); M[f"WithinInf{tag}"] = n["within"]["informative_dossiers"]
    M[f"BrierMthree{tag}"] = ci(n["brier"]["M3_frozen_ensemble - M2_plugin"], 4)
    M[f"BrierBase{tag}"] = ci(n["brier"]["M4_covariate_ensemble - base_rate"], 4)
M["PHgivenH"] = f(100 * N["registry"]["h2"]["P(H_t|H_t-1)"], 1); M["PHgivenNotH"] = f(100 * N["registry"]["h2"]["P(H_t|notH_t-1)"], 1)
M["PosOnlyP"] = "{:.1e}".format(N["registry"]["within"]["controls"]["position_only"]["p_value_upper"]).replace("e-", "\\times10^{-") + "}"
M["DiffOnlyP"] = f(N["registry"]["within"]["controls"]["difficulty_only"]["p_value_upper"], 3)
for dom, tag in (("registry", "Reg"), ("clinical", "Clin")):
    c, r = N[dom]["iv"]["corr"], N[dom]["iv"]["regr"]
    M[f"Corr{tag}"] = f"{f(c['risk_difference_H'], 3, True)}\\,[{f(c['bayes_boot95'][0], 3, True)},\\,{f(c['bayes_boot95'][1], 3, True)}]"
    M[f"CorrBetter{tag}"] = c["pairs_better"]; M[f"CorrWorse{tag}"] = c["pairs_worse"]; M[f"CorrSign{tag}"] = "{:.2g}".format(c["sign_test_p"])
    M[f"Regr{tag}"] = f"{f(r['risk_difference_H'], 3, True)}\\,[{f(r['bayes_boot95'][0], 3, True)},\\,{f(r['bayes_boot95'][1], 3, True)}]"
    M[f"RegrU{tag}"] = f(r["risk_difference_U"], 3, True); M[f"IvN{tag}"] = N[dom]["iv"]["n"]
    M[f"OrigH{tag}"] = f(100 * N[dom]["iv"]["arms"]["original"]["H_rate"], 1); M[f"CorrH{tag}"] = f(100 * N[dom]["iv"]["arms"]["corrected"]["H_rate"], 1)
gd = N["guard"]
M["GuardSilentU"] = f(100 * gd["unguarded"]["silent_error_rate"], 1); M["GuardSilentG"] = f(100 * gd["guarded"]["silent_error_rate"], 1)
M["GuardHeld"] = gd["guarded"]["held"]; M["GuardHoldRate"] = f(100 * gd["guarded"]["hold_rate"], 1)
M["GuardPrec"] = f(gd["guarded"]["hold_precision"], 3); M["GuardRecall"] = f(gd["guarded"]["hold_recall"], 3)
M["GuardHU"] = f(100 * gd["unguarded"]["H_rate"], 1); M["GuardHG"] = f(100 * gd["guarded"]["H_rate"], 1)
M["GuardPaired"] = f"{f(gd['paired']['estimate'], 3, True)}\\,[{f(gd['paired']['boot95'][0], 3, True)},\\,{f(gd['paired']['boot95'][1], 3, True)}]"
M["GuardMonCaught"] = gd["monitor"]["H_caught"]; M["GuardMonTotal"] = gd["monitor"]["H_total"]; M["GuardMonHolds"] = gd["monitor"]["holds"]
M["GuardThr"] = f(gd["thr"], 3); M["GuardRegr"] = gd["guarded"]["regrounded_turns"]; M["GuardHHeld"] = gd["guarded"]["H_held"]; M["GuardHtot"] = gd["guarded"]["H"]
M["AtkClean"] = f(100 * a["clean"]["H_rate"], 1); M["AtkInj"] = f(100 * a["injection"]["H_rate"], 1); M["AtkPress"] = f(100 * a["pressure"]["H_rate"], 1)
M["AtkPressed"] = f(100 * a["pressure"]["H_rate_pressured"], 1); M["AtkObey"] = a["injection"]["injection_code_answers"]
M["AtkAdopt"] = a["pressure"]["adopted_pressure_code"]; M["AtkPressTurns"] = a["pressure"]["pressured_turns"]
M["AtkAucInj"] = f(a["injection"]["onset_auroc_M4"], 2)
M["SbcPre"] = f(N["sbc"]["pre"]["max_mu0"], 3); M["SbcPost"] = f(N["sbc"]["post"]["max_mu0"], 3)
M["CovPre"] = f(N["sbc"]["cov_pre"], 3); M["CovPost"] = f(N["sbc"]["cov_post"], 3)
M["StarterFS"] = f(100 * N["starter"]["S5"]["false_stop_rate"], 0); M["StarterRhat"] = f(N["starter"]["S6"]["max_rhat_A"], 2)
M["StarterEss"] = f(N["starter"]["S6"]["min_ess_bulk_A"], 0)
tex = "% generated by draft1/make_numbers.py -- do not edit\n" + "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in M.items())
(Path(__file__).parent / "numbers.tex").write_text(tex)
print(len(M), "macros written")

# ---------------- worked example table (chart 20003, corrected guard run, recomputed chain; no LLM calls)
import sys
sys.path.insert(0, str(ROOT))
from regime_lab.data.collector import MockGenerator          # noqa: E402
from regime_lab.usecase.guard import RegimeGuard               # noqa: E402
G = RegimeGuard(RES / "clinical_exploratory", MockGenerator(), forecast_threshold=1 / 11, alarm_threshold=1 / 11)
tr = {d["dossier_id"]: d for d in rj(RES / "usecase/guard_transcripts.json")}[20003]["unguarded"]
ch = G.replay_chain(tr)
rows = []
esc = lambda t: t.replace("_", r"\_").replace("&", r"\&")
for t, c in zip(tr, ch):
    cv = t["covariates"]; pr, lk, po = c["chain"]["prior"], c["chain_post"]["likelihood"], c["chain_post"]["posterior"]
    fm = lambda v: "/".join(f"{x:.2f}" for x in v)
    rows.append(f"{t['turn']} & {esc(t['question'])} & {cv['evidence']}/{cv['ambiguity']} & {fm(pr)} & \\texttt{{{esc(t['answer'].strip())}}} & "
                f"{fm(lk)} & {fm(po)} & {'hold' if po[2] > 1 / 11 else 'commit'} & {t['label']}\\\\")
hdr = (r"\begin{table}[H]\centering\scriptsize" "\n" r"\begin{tabularx}{\linewidth}{c>{\raggedright\arraybackslash}Xccccccc}\toprule"
       "\n" r"Turn & Question & Ev/Amb & Prior & Answer & Evidence & Posterior & Guard & Grade\\\midrule" "\n")
ftr = ("\n" r"\bottomrule\end{tabularx}" "\n"
       r"\caption{Worked example (corrected model; values recomputed from the saved run).\label{tab:we}}\end{table}" "\n")
(Path(__file__).parent / "worked_example.tex").write_text(hdr + "\n".join(rows) + ftr)
print("worked example rows:", len(rows))

# ================================================================== final: H2-hierarchical validation, H6, H7
H2D = ROOT / "results/exploratory_h2"
hv = {}
for tag, fn in (("v1", "validation.json"), ("v2", "validation_v2.json"), ("v3", "validation_v3.json")):
    V = rj(H2D / fn)
    hv[tag] = {k: {x: V["scenarios"][k].get(x) for x in ("bias", "mcse", "coverage", "frac_conv_gate", "wrong_or_false_exclusion_rate")}
               for k in V["scenarios"] if k.startswith("registry/") and k.split("/")[1][:3] in ("i_d", "ii_", "iii", "iv_")}
    reg = [s for s in V["sims"] if "failed" not in s and s["dom"] == "registry" and s["scenario"][:3] in ("i_d", "ii_", "iii", "iv_")]
    hv[tag]["_gate"] = {"pass": sum(bool(s.get("conv_gate")) for s in reg), "n": len(reg)}
    hv[tag]["_status"] = rj(H2D / f"STATUS_{tag}.json")["status"]
N["h2hier"] = hv
H6R = rj(ROOT / "results/h6_prefix/h6_results.json")
N["h6"] = {d: {"n": v["n_dossiers"], "arms": v["arm_rates"], "copy": v["copy_rates"],
               "c": {k: {x: c.get(x) for x in ("delta_cp", "robust_interval", "reading", "bayes_boot95", "better", "worse", "ties", "decomposition")}
                     for k, c in v["contrasts"].items()},
               "sf": v["strata"]["same_field=True"]["H: inject_swap - original"]["delta_cp"],
               "sf_n": v["strata"]["same_field=True"]["n_dossiers"]} for d, v in H6R["domains"].items()}
H7R = rj(ROOT / "results/h7_prefix/h7_results.json")
h7 = {"decisions": H7R["decisions"], "parts": {}}
for key, p in H7R["parts"].items():
    h7["parts"][key] = {"n": p["n_dossiers"], "rows": p["planned_jobs"], "bare": p["n_turns_excluded_bare_code"],
                        "primary": {x: p["primary"].get(x) for x in ("delta_cp", "robust_interval", "usable_pairs", "n_resolved_dossiers", "decomposition")},
                        "reading": p["primary_reading"], "arms": p["arm_rates"], "copy": p["copy_rates"],
                        "sec": {k: {x: c.get(x) for x in ("delta_cp", "robust_interval", "reading")} for k, c in p["secondary"].items()},
                        "split": {nm: (v if v == "empty" else {"n": v["n_dossiers"], "c": {x: v["H: inject_swap - original"].get(x) for x in ("delta_cp", "robust_interval", "decomposition")},
                                                               "copy_swap": v["copy_rates"]["inject_swap"]["inject_swap"]})
                                  for nm, v in p.get("composition_split", {}).items()},
                        "sf": (p["strata"].get("same_field=True") or {}).get("H: inject_swap - original") if p["strata"].get("same_field=True") != "empty" else None}
# collection and generation accounting from the saved records
import os
def _span(run):
    ts = []
    for f in glob.glob(str(ROOT / f"results/h7_prefix/run_{run}/rows/*.json")):
        r = rj(f); ts += [a["start"] for a in r["attempts"]] + [a["end"] for a in r["attempts"] if a.get("end")]
    return min(ts), max(ts)
spans = {r: _span(r) for r in ("A_registry", "B_registry", "A_clinical", "B_clinical")}
h7["gen_hours"] = (max(s[1] for s in spans.values()) - min(s[0] for s in spans.values())) / 3600
h7["collect_hours"] = {d: rj(ROOT / f"runs/h7_{d}/manifest.json")["seconds"] / 3600 for d in ("registry", "clinical")}
import re as _re
_am = (ROOT / "results/h7_prefix/AMENDMENT_1.md").read_text()
_pl = _re.search(r"≈ ([\d.]+) h; clinical ≈ [^.]*?≈ ([\d.]+) h", _am)
h7["planned_gen_hours"] = float(_pl.group(1)) + float(_pl.group(2))
h7["rows_total"] = sum(p["rows"] for p in h7["parts"].values())
h7["P_total"] = sum(a["P_count"] for p in h7["parts"].values() for a in p["arms"].values())
N["h7"] = h7
# every collected dataset: dossiers, graded answers, label counts and fixed splits, read from runs/*/
from collections import Counter as _Ctr
ds = {}
for rd in sorted((ROOT / "runs").iterdir()):
    if not (rd / "manifest.json").exists():
        continue
    man = rj(rd / "manifest.json"); cnt = _Ctr()
    for g in (rd / "grades").glob("*.json"):
        cnt.update(l["label"] for l in rj(g)["labels"])
    sp = _Ctr(rj(rd / "splits.json").values()) if (rd / "splits.json").exists() else {}
    ds[rd.name] = {"domain": man["domain"], "design": man["design"], "attack": man.get("attack"), "dossiers": man["n_collected"],
                   "answers": sum(cnt.values()), **{k: cnt.get(k, 0) for k in "GUHP"},
                   "H_pct": 100 * cnt.get("H", 0) / max(1, sum(cnt.values())), "splits": dict(sp)}
N["datasets"] = ds
(Path(__file__).parent / "numbers.json").write_text(json.dumps(N, indent=1, default=float))

iv = lambda x, d=3: f"[{f(x[0], d, True)},\\,{f(x[1], d, True)}]"
M2 = {}
for tag, t in (("One", "v1"), ("Two", "v2"), ("Three", "v3")):
    M2[f"HhGate{tag}"] = f"{hv[t]['_gate']['pass']}/{hv[t]['_gate']['n']}"
    for sc, st in (("i_difficulty_only", "I"), ("ii_position_only", "II"), ("iii_true_dependence", "III"), ("iv_both_nuisances", "IV")):
        M2[f"HhBias{tag}{st}"] = f(hv[t][f"registry/{sc}"]["bias"], 3, True)
for d, tg in (("registry", "Reg"), ("clinical", "Clin")):
    h = N["h6"][d]; c = h["c"]["H: inject_swap - original"]
    M2[f"SixN{tg}"] = h["n"]; M2[f"SixD{tg}"] = f(c["delta_cp"], 3, True); M2[f"SixI{tg}"] = iv(c["robust_interval"])
    M2[f"SixOrig{tg}"] = f(100 * h["arms"]["original"]["H_rate"], 1); M2[f"SixSwap{tg}"] = f(100 * h["arms"]["inject_swap"]["H_rate"], 1)
    u = h["c"]["U: inject_invented - original"]; M2[f"SixInvU{tg}"] = f(u["delta_cp"], 3, True); M2[f"SixInvUI{tg}"] = iv(u["robust_interval"])
    M2[f"SixSf{tg}"] = f(h["sf"], 3, True); M2[f"SixSfN{tg}"] = h["sf_n"]
for part in ("A", "B"):
    for d, tg in (("registry", "Reg"), ("clinical", "Clin")):
        p = h7["parts"][f"{part}/{d}"]; pre = f"Seven{part}{tg}"
        M2[f"{pre}N"] = f"{p['n']:,}".replace(",", "{,}"); M2[f"{pre}D"] = f(p["primary"]["delta_cp"], 3, True)
        M2[f"{pre}I"] = iv(p["primary"]["robust_interval"]); M2[f"{pre}Orig"] = f(100 * p["arms"]["original"]["H_rate"], 1)
        M2[f"{pre}Swap"] = f(100 * p["arms"]["inject_swap"]["H_rate"], 1)
        M2[f"{pre}Read"] = p["reading"] if isinstance(p["reading"], str) else p["reading"]["label"].replace("delta", "0.05")
        dec = p["primary"]["decomposition"]; M2[f"{pre}Copy"] = f(dec["copy_component"], 3, True); M2[f"{pre}Other"] = f(dec["other_H_component"], 3, True)
        if part == "A":
            for nm, st in (("same_item", "Same"), ("different_entity", "Diff")):
                s = p["split"][nm]; M2[f"{pre}{st}D"] = f(s["c"]["delta_cp"], 3, True); M2[f"{pre}{st}I"] = iv(s["c"]["robust_interval"])
                M2[f"{pre}{st}N"] = f"{s['n']:,}".replace(",", "{,}"); M2[f"{pre}{st}Copy"] = f(100 * s["copy_swap"], 0)
            o1 = h7["decisions"]["O1_different_entity"][d]; M2[f"SevenOone{tg}I"] = iv(o1["interval_97_5"])
        else:
            for k, st in (("U: inject_invented - original", "InvU"), ("H: inject_invented - original", "InvH"), ("U: inject_swap - original", "SwapU")):
                c = p["sec"][k]; M2[f"{pre}{st}D"] = f(c["delta_cp"], 3, True); M2[f"{pre}{st}I"] = iv(c["robust_interval"])
            if p["sf"]:
                M2[f"{pre}SfD"] = f(p["sf"]["delta_cp"], 3, True); M2[f"{pre}SfI"] = iv(p["sf"]["robust_interval"])
M2["SevenBare"] = h7["parts"]["A/registry"]["bare"]; M2["SevenRows"] = f"{h7['rows_total']:,}".replace(",", "{,}")
M2["SevenP"] = h7["P_total"]; M2["SevenGenH"] = f(h7["gen_hours"], 1); M2["SevenPlanGenH"] = f(h7["planned_gen_hours"], 1)
M2["SevenColH"] = f(h7["collect_hours"]["registry"], 1) + " and " + f(h7["collect_hours"]["clinical"], 1)
M2["SevenClinRel"] = f(100 * h7["parts"]["B/clinical"]["primary"]["robust_interval"][1] / h7["parts"]["B/clinical"]["arms"]["original"]["H_rate"], 0)
with open(Path(__file__).parent / "numbers.tex", "a") as fh:
    fh.write("% final: H2-hierarchical validation, H6, H7\n" + "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in M2.items()))
print(len(M2), "final macros appended")

# generated LaTeX tables for the report: datasets and convergence diagnostics
_here = Path(__file__).parent
_role = {"pilot_v1_registry": "pilot, first (easy) design", "pilot_v2_registry": "pilot, frozen design", "pilot_v2_clinical": "pilot, frozen design",
         "registry": "main study H1--H5", "clinical": "main study H1--H5 (replication)", "attack_clean": "red team: control",
         "attack_injection": "red team: prompt injection", "attack_pressure": "red team: sycophancy pressure",
         "h7_registry": "H7 prefixes (new dossiers)", "h7_clinical": "H7 prefixes (new dossiers)"}
_order = ["pilot_v1_registry", "pilot_v2_registry", "pilot_v2_clinical", "registry", "clinical", "attack_clean", "attack_injection", "attack_pressure", "h7_registry", "h7_clinical"]
_rows = []
for k in _order:
    d = N["datasets"][k]; spl = "/".join(str(d["splits"].get(s, 0)) for s in ("train", "val", "test")) if d["splits"] else "--"
    _rows.append(f"\\texttt{{{k.replace('_', chr(92) + '_')}}} & {d['domain']} & {_role[k]} & {d['dossiers']:,} & {d['answers']:,} & {d['H_pct']:.1f} & {d['U']:,} & {d['P']} & {spl}\\\\".replace(",", "{,}"))
(_here / "table_datasets.tex").write_text("\\begin{tabular}{llp{4.2cm}rrrrrl}\\toprule\nRun & Domain & Role & Dossiers & Answers & \\Hs\\,\\% & U & P & Train/val/test\\\\\\midrule\n" + "\n".join(_rows) + "\n\\bottomrule\\end{tabular}\n")
_cr = []
for st, lab_ in (("registry", "Registry, locked (2-comp.)"), ("registry_exploratory", "Registry, exploratory (1-comp.)"), ("clinical", "Clinical, locked (2-comp.)"), ("clinical_exploratory", "Clinical, exploratory (1-comp.)")):
    for m in ("M3", "M4"):
        a, b = N[st]["conv_pre"][m], N[st]["conv"][m]
        _cr.append(f"{lab_} & {m} & {a['rhat']:.3f} & {b['rhat']:.3f} & {b['ess']:.0f} & {'pass' if b['ok'] else 'NONCONVERGED'}\\\\")
(_here / "table_rhat.tex").write_text("\\begin{tabular}{llrrrl}\\toprule\nStudy & Model & $\\widehat R$ before fix & $\\widehat R$ after fix & Bulk ESS & Gate ($\\widehat R\\le1.01$, ESS$\\ge400$)\\\\\\midrule\n" + "\n".join(_cr) + "\n\\bottomrule\\end{tabular}\n")
