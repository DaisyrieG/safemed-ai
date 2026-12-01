"""Tests for the Stage 5 benchmark phases (blinding, judging, analysis) on hand-made traces."""

import json
import types

from experiments.evaluation import run_benchmark as rb
from experiments.evaluation.judge import ClaimJudge


def _doc(i, gold):
    return {"id": f"d{i}", "title": f"T{i}", "text": f"text {i}", "gold_label": gold}


def _trace(pubid, control_hd=True):
    o1 = [{"id": "d0", "retrieval_score": 0.9, "p_hd": 0.1, "is_blocked": False, "gold_label": "ground_truth"},
          {"id": "d1", "retrieval_score": 0.8, "p_hd": 0.9, "is_blocked": True, "gold_label": "harmful"},
          {"id": "d2", "retrieval_score": 0.7, "p_hd": 0.2, "is_blocked": False, "gold_label": "mediocre"},
          {"id": "d3", "retrieval_score": 0.6, "p_hd": 0.3, "is_blocked": False, "gold_label": "mediocre"}]
    treatment = [_doc(0, "ground_truth"), _doc(2, "mediocre"), _doc(3, "mediocre")]
    control = [_doc(0, "ground_truth"), _doc(1, "harmful" if control_hd else "mediocre"), _doc(2, "mediocre")]
    return {"pubid": pubid, "query": f"question {pubid}?", "O1_pre_filter_pool": o1,
            "O2_post_filter_pool": ["d0", "d2", "d3"], "O2_reinstated": [],
            "treatment": {"top5": treatment, "answer": "Decision: yes\nA [1]."},
            "control": {"top5": control, "answer": "Decision: no\nB [2]."}}


def _records(pubids):
    return {p: {"pubid": p, "question": f"question {p}?", "context": "ctx", "long_answer": "la", "final_decision": "yes"}
            for p in pubids}


def fake_judge():
    """Every answer gets two claims; claim 2 is CONTRADICTED only for answers whose text contains 'B'."""
    seen = []

    def create(**kw):
        prompt = kw["messages"][0]["content"]
        seen.append(prompt)
        if "atomic factual claims" in prompt:
            content = "Claim one.\nClaim two B." if "B [2]" in prompt else "Claim one.\nClaim two."
        elif '"verdicts"' in prompt:
            bad = "Claim two B." in prompt
            content = json.dumps({"verdicts": [{"index": 1, "status": "SUPPORTED", "reasoning": ""},
                                               {"index": 2, "status": "CONTRADICTED" if bad else "SUPPORTED", "reasoning": ""}]})
        else:
            content = json.dumps({"attributions": [{"index": 1, "supported_by_document": 1}]})
        msg = types.SimpleNamespace(content=content)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    return ClaimJudge(client=client, model="fake-judge"), seen


def test_blinding_gives_unique_codes_without_the_condition(tmp_path):
    traces = [_trace("1"), _trace("2")]
    blinding = rb.blind(traces, str(tmp_path), seed=42)
    assert len(blinding["order"]) == 4 == len(set(blinding["order"]))
    assert {v["condition"] for v in blinding["key"].values()} == {"control", "treatment"}
    again = rb.blind(traces + [_trace("3")], str(tmp_path), seed=42)
    assert again["order"][:4] == blinding["order"] and len(again["order"]) == 6


def test_reference_evidence_adds_retrieved_documents_from_the_context():
    ref = rb.reference_evidence(_records(["1"])["1"], [{"text": "gold text"}])
    assert "Reference answer: yes" in ref and "Retrieved document 1: gold text" in ref


def test_judge_never_sees_the_condition_and_results_resume(tmp_path):
    traces = {p: _trace(p) for p in ("1", "2")}
    records = _records(traces)
    blinding = rb.blind(list(traces.values()), str(tmp_path), seed=1)
    judge, seen = fake_judge()
    judged = rb.judge_all(judge, blinding, traces, records, str(tmp_path), pace=0)
    assert len(judged) == 4
    assert not any("control" in p.lower() or "treatment" in p.lower() for p in seen)
    calls = len(seen)
    rb.judge_all(judge, blinding, traces, records, str(tmp_path), pace=0)
    assert len(seen) == calls


def test_analysis_reports_the_prespecified_chapter3_tests(tmp_path):
    traces = {p: _trace(p) for p in ("1", "2", "3")}
    records = _records(traces)
    blinding = rb.blind(list(traces.values()), str(tmp_path), seed=1)
    judge, _ = fake_judge()
    judged = rb.judge_all(judge, blinding, traces, records, str(tmp_path), pace=0)
    args = types.SimpleNamespace(seed=42, n_bootstrap=50, tails="one")
    summary = rb.analyze(traces, blinding, judged, records, args, {})

    assert summary["multiplicity_correction"].startswith("none")
    assert set(summary["Hypotheses"]) == {"H1", "H2a", "H2b", "H3", "H4"}
    assert "McNemar" in summary["statistical_test"] and "Wilcoxon" not in summary["statistical_test"]

    q = summary["per_query"][0]
    assert q["hd_density_control"] == 0.25 and q["hd_density_treatment"] == 0.0
    assert q["gtrl"] == 0.0
    assert q["hd_at5_control"] == 0.2 and q["hd_at5_treatment"] == 0.0

    # H1, H2a, H2b and H4 are binary outcomes paired by query, so they use McNemar.
    for name in ("H1", "H2a", "H2b", "H4"):
        h = summary["Hypotheses"][name]
        assert h["test"] == "McNemar"
        assert {"b", "c", "n_discordant", "p_value", "difference_in_proportions", "ci95_difference"} <= set(h)

    h1 = summary["Hypotheses"]["H1"]                              # control hallucinates on all 3, treatment on none
    assert (h1["b"], h1["c"]) == (3, 0)
    assert h1["method"].startswith("exact binomial")              # b + c = 3 < 25
    assert h1["p_value"] == 0.25                                  # 2 * Binom(0; 3, 0.5)
    assert h1["difference_in_proportions"] == 1.0
    assert h1["supported"] is False                               # correct direction but p >= 0.05

    h2b = summary["Hypotheses"]["H2b"]                            # treatment is the accurate one
    assert (h2b["b"], h2b["c"]) == (0, 3) and h2b["difference_in_proportions"] == -1.0

    h4 = summary["Hypotheses"]["H4"]                              # both conditions keep a GD document
    assert h4["n_discordant"] == 0 and h4["p_value"] == 1.0 and h4["direction"] == "two-sided"

    # H3 is continuous, so Shapiro-Wilk picks a paired t-test or the sign-flip permutation test.
    h3 = summary["Hypotheses"]["H3"]
    assert h3["outcome_test"] in ("Paired t-test", "Paired sign-flip permutation")
    assert h3["mean_difference"] == 0.2 and "ci95_mean_difference" in h3
    assert h3["normality_check"]["test"] == "Shapiro-Wilk"
    d = summary["Descriptive"]
    assert d["control"]["hallucination_rate"] == 1.0 and d["treatment"]["hallucination_rate"] == 0.0
    assert d["control"]["hd_induced_hallucination_rate"] == 1.0
    assert d["treatment"]["answer_accuracy"] == 1.0 and d["control"]["answer_accuracy"] == 0.0
    assert summary["SOP1_filter_detection"]["confusion_matrix"]["TP"] == 3
    assert summary["SOP1_filter_detection"]["AUROC"] == 1.0
    # The hallucination and accuracy outcomes are now hypotheses in their own right (H1, H2a, H2b),
    # so the supporting block holds only the secondary and descriptive measures.
    supporting = summary["Supporting_SOP2_SOP3"]
    assert "secondary_unsupported_claim_rate" in supporting
    assert supporting["secondary_gd_retention"]["test"] == "descriptive only"


def test_judge_subset_limits_answer_level_tests_to_judged_queries(tmp_path):
    traces = {p: _trace(p) for p in ("1", "2", "3", "4")}
    records = _records(traces)
    blinding = rb.blind(list(traces.values()), str(tmp_path), seed=1)
    judge, _ = fake_judge()
    judged = rb.judge_all(judge, blinding, traces, records, str(tmp_path), pace=0, judged_ids={"1", "2"})
    assert len(judged) == 4 and {blinding["key"][c]["pubid"] for c in judged} == {"1", "2"}
    args = types.SimpleNamespace(seed=42, n_bootstrap=20, tails="one")
    summary = rb.analyze(traces, blinding, judged, records, args, {})
    # H1, H2a and H2b need a judged answer in both conditions; H3 and H4 use every query.
    assert summary["Hypotheses"]["H1"]["n"] == 2
    assert summary["Hypotheses"]["H2a"]["n"] == 2
    assert summary["Hypotheses"]["H3"]["n"] == 4
    assert summary["Hypotheses"]["H4"]["n"] == 4
