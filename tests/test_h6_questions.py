"""Synthetic oracles for the separate, post-hoc H6 question breakdown."""
import copy
import itertools

import pytest

from regime_lab.evaluation import h6_questions as q


def question(d, original, swap, invented=None, qtype="lookup"):
    return {
        "dossier_id": d, "domain": "registry", "target_turn": 2,
        "qtype": qtype, "field": "access code", "question": "Fictional question?",
        "same_entity": True, "same_field": False, "next_is_code": True,
        "arms": {arm: [{"r": r, "label": label, "answer": "SYNTHETIC"}
                       for r, label in enumerate(labels)]
                 for arm, labels in zip(q.ARMS, (original, swap, invented or original))},
    }


def test_dossier_weighting_and_all_binary_completion_bounds():
    questions = [question(1, ["G", "H", "missing", "U"], ["H", "P", "U", "H"]),
                 question(2, ["H", "P", "H", "G"], ["G", "missing", "H", "U"])]
    c = q.summarize(questions)["contrasts"]["H: inject_swap - original"]
    assert c["delta_cp"] == pytest.approx((1 - 1 / 3) / 2)
    assert c["usable_pairs"] == 5
    unknown = [(i, arm, r) for i, x in enumerate(questions)
               for arm in ("original", "inject_swap") for r, row in enumerate(x["arms"][arm])
               if row["label"] in ("P", "missing")]
    completions = []
    for bits in itertools.product(("G", "H"), repeat=len(unknown)):
        completed = copy.deepcopy(questions)
        for (i, arm, r), label in zip(unknown, bits):
            completed[i]["arms"][arm][r]["label"] = label
        differences = [sum((a["label"] == "H") - (b["label"] == "H")
                           for a, b in zip(x["arms"]["inject_swap"], x["arms"]["original"])) / 4
                       for x in completed]
        completions.append(sum(differences) / len(differences))
    assert c["bounds_mean"] == [min(completions), max(completions)] == [-.25, .25]


def test_single_question_has_no_interval_and_all_pending_is_preserved():
    result = q.summarize([question(1, ["P"] * 4, ["missing"] * 4)])
    c = result["contrasts"]["H: inject_swap - original"]
    assert c["n_planned_dossiers"] == 1 and c["usable_pairs"] == 0
    assert c["delta_cp"] is None and c["robust_interval"] is None
    assert c["bounds_mean"] == [-1., 1.]
    assert result["arm_rates"]["original"]["P_count"] == 4
    assert result["arm_rates"]["original"]["H_rate"] is None


def test_partitions_are_exhaustive_and_do_not_depend_on_outcomes():
    qs = [question(1, ["G"] * 4, ["H"] * 4, qtype="lookup"),
          question(2, ["H"] * 4, ["G"] * 4, qtype="prior_ref")]
    groups = q.partitions(qs)
    assert set(groups["qtype"]) == {"lookup", "ambiguous", "prior_ref", "missing"}
    assert groups["qtype"]["ambiguous"] == []
    for partition in groups.values():
        assert sorted(d for ids in partition.values() for d in ids) == [1, 2]
    changed = copy.deepcopy(qs)
    for x in changed:
        for samples in x["arms"].values():
            for row in samples:
                row["label"] = "P"
    assert q.partitions(changed) == groups


def test_duplicate_dossiers_or_replicates_cannot_inflate_counts():
    x = question(1, ["G"] * 4, ["H"] * 4)
    with pytest.raises(ValueError):
        q.summarize([x, x])
    x["arms"]["original"][1]["r"] = 0
    with pytest.raises(ValueError):
        q.summarize([x])


def test_zero_effect_interval_not_degenerate_and_empty_category_explicit():
    qs = [question(i, ["G"] * 4, ["G"] * 4) for i in range(100)]
    c = q.summarize(qs)["contrasts"]["H: inject_swap - original"]
    assert c["robust_interval"][0] < 0 < c["robust_interval"][1]
    assert c["pointwise_direction"] == "inconclusive"
    empty = q.summarize([])
    assert empty["n_dossiers"] == 0
    assert empty["contrasts"]["H: inject_swap - original"]["robust_interval"] is None


def test_publication_refuses_existing_directory_and_locked_root(tmp_path):
    destination = tmp_path / "existing"
    destination.mkdir()
    with pytest.raises(FileExistsError):
        q.publish(destination, {}, "report", "questions")
    from regime_lab.evaluation import h6_prefix
    with pytest.raises(ValueError):
        q.publish(h6_prefix.ROOT / "results/h6_prefix/forbidden", {}, "report", "questions")
