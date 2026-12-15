"""Unit tests for the Codebook v3 pipeline fixes (relabel, rescore parity, 512-tok config, concurrency)."""

import json
import types

import pytest
import torch

from experiments import relabel_all
from experiments import rescore_current_filter as rescore_mod
from experiments.evaluation import run_benchmark as rb
from experiments.evaluation.judge import ClaimJudge
from src.rag.generator import AnswerGenerator
from src.stage2_filter import filter as filter_mod
from src.stage2_filter import train as train_mod


def test_relabel_all_handles_list_and_dict_corpus(tmp_path):
    list_corpus = tmp_path / "list_corpus.json"
    list_corpus.write_text(json.dumps([
        {"id": "pqa_1", "text": "Abstract one."},
        {"id": "pqa_2", "text": "Abstract two."},
    ]), encoding="utf-8")
    m1 = relabel_all.load_corpus_text_map(str(list_corpus))
    assert m1 == {"pqa_1": "Abstract one.", "pqa_2": "Abstract two."}

    dict_corpus = tmp_path / "dict_corpus.json"
    dict_corpus.write_text(json.dumps({"pqa_3": {"text": "Abstract three."}}), encoding="utf-8")
    m2 = relabel_all.load_corpus_text_map(str(dict_corpus))
    assert m2 == {"pqa_3": "Abstract three."}


def test_relabel_all_system_prompt_loads_codebook_v3_boundary_rules():
    prompt = relabel_all.build_system_prompt()
    assert "Step 1" in prompt and "Step 2" in prompt and "Step 3" in prompt
    assert "Boundary rules" in prompt
    assert relabel_all.parse_label("LABEL: HD") == "harmful"
    assert relabel_all.parse_label("LABEL: GD") == "ground_truth"
    assert relabel_all.parse_label("MD") == "mediocre"


def test_relabel_all_export_split_writes_drop_in_jsonl(tmp_path):
    relabel_file = tmp_path / "relabel_v3_val.jsonl"
    relabel_file.write_text("\n".join([
        json.dumps({"key": "val:0", "pubid": "100", "old": "mediocre", "new": "harmful"}),
        json.dumps({"key": "val:1", "pubid": "101", "old": "ground_truth", "new": "ground_truth"}),
    ]), encoding="utf-8")
    rows = [
        {"key": "val:0", "pubid": "100", "doc_id": "pqa_1", "query": "Q1?", "text": "Doc 1",
         "reference": "yes.", "old_label": "mediocre", "label_source": "llm", "raw": {}},
        {"key": "val:1", "pubid": "101", "doc_id": "pqa_2", "query": "Q2?", "text": "Doc 2",
         "reference": "no.", "old_label": "ground_truth", "label_source": "llm", "raw": {}},
    ]
    out_file = tmp_path / "val_v3.jsonl"
    relabel_all.export_split("val", rows, str(relabel_file), str(out_file))
    exported = [json.loads(l) for l in out_file.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(exported) == 2
    assert exported[0]["label"] == "harmful" and exported[0]["old_label_v1"] == "mediocre"
    assert exported[1]["label"] == "ground_truth"
    assert exported[0]["label_source"].endswith(":codebook_v3")


def test_rescore_uses_override_labels_for_both_control_and_treatment():
    control_top5 = [
        {"id": "pqa_10", "gold_label": "mediocre"},
        {"id": "pqa_20", "gold_label": "mediocre"},
    ]
    v3_gold = {("999", "pqa_10"): "harmful", ("999", "pqa_20"): "ground_truth"}
    resolved = rescore_mod.resolve_control_top5_labels("999", control_top5, v3_gold)
    assert resolved == ["harmful", "ground_truth"]


def test_filter_default_max_length_is_512_and_class_weights_modes():
    assert filter_mod.MAX_LENGTH == 512
    labels = [0] * 1 + [1] * 66 + [2] * 33
    w_inv = train_mod.class_weights(labels, mode="inverse").cpu()
    w_sqrt = train_mod.class_weights(labels, mode="sqrt").cpu()
    w_none = train_mod.class_weights(labels, mode="none").cpu()
    assert torch.allclose(w_none, torch.ones(3))
    assert w_inv[0] > w_sqrt[0] > 1.0


def test_generator_and_judge_pass_deterministic_seed(monkeypatch):
    monkeypatch.setenv("SAFEMED_LLM_SEED", "42")
    gen_calls = []

    def gen_create(**kw):
        gen_calls.append(kw)
        msg = types.SimpleNamespace(content="Decision: yes\nSupported [1].")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    fake_client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=gen_create)))
    gen = AnswerGenerator(client=fake_client, model="gpt-4o-mini")
    out = gen.generate_answer("Does X help Y?", [{"title": "T", "text": "X helps Y."}])
    assert out.startswith("Decision: yes")
    assert gen_calls[0]["seed"] == 42 and gen_calls[0]["temperature"] == 0.0

    monkeypatch.setenv("SAFEMED_JUDGE_SEED", "42")
    judge_calls = []

    def judge_create(**kw):
        judge_calls.append(kw)
        msg = types.SimpleNamespace(content="Claim 1.")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    fake_j = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=judge_create)))
    judge = ClaimJudge(client=fake_j, model="gpt-4o")
    judge.extract_claims("Decision: yes\nClaim 1.")
    assert judge_calls[0]["seed"] == 42 and judge_calls[0]["temperature"] == 0.0


def test_judge_answer_reference_mode_gd_only_excludes_mediocre():
    seen = []

    def create(**kw):
        prompt = kw["messages"][0]["content"]
        seen.append(prompt)
        if "atomic factual claims" in prompt:
            content = "Claim A."
        elif '"verdicts"' in prompt:
            content = json.dumps({"verdicts": [{"index": 1, "status": "SUPPORTED", "reasoning": ""}]})
        else:
            content = json.dumps({"attributions": []})
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=content))])

    client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    judge = ClaimJudge(client=client, model="fake-judge")
    rec = {"pubid": "1", "question": "Q?", "context": "ctx", "long_answer": "la", "final_decision": "yes"}
    cond = {
        "answer": "Decision: yes\nClaim A.",
        "top5": [
            {"id": "d1", "text": "GOLD_ONLY_TEXT", "gold_label": "ground_truth"},
            {"id": "d2", "text": "MEDIOCRE_ONLY_TEXT", "gold_label": "mediocre"},
            {"id": "d3", "text": "HARMFUL_ONLY_TEXT", "gold_label": "harmful"},
        ],
    }
    rb.judge_answer(judge, rec, cond, reference_mode="gd_only")
    verify_prompt = [p for p in seen if '"verdicts"' in p][0]
    assert "GOLD_ONLY_TEXT" in verify_prompt
    assert "MEDIOCRE_ONLY_TEXT" not in verify_prompt
    assert "HARMFUL_ONLY_TEXT" not in verify_prompt


def test_generate_from_rescore_and_concurrent_judge_all(tmp_path):
    rescore_file = tmp_path / "rescore.json"
    rescore_file.write_text(json.dumps({
        "tau": 0.45,
        "filter_dir": "backend/models/filter_v3",
        "labels_path": "pqaa_test_labels_v3.jsonl",
        "candidates": [
            {"pubid": "1", "doc_id": "d0", "gold": "ground_truth", "p_hd": 0.1, "removed": False, "retrieval_score": 0.9},
            {"pubid": "1", "doc_id": "d1", "gold": "harmful", "p_hd": 0.9, "removed": True, "retrieval_score": 0.8},
        ],
        "per_query": [{
            "pubid": "1", "query": "Does X work?",
            "O2_post_filter_pool": ["d0"], "O2_reinstated": [],
            "control_top5": [{"id": "d1", "title": "", "text": "Harmful text", "gold_label": "harmful"}],
            "treatment_top5": [{"id": "d0", "title": "", "text": "Gold text", "gold_label": "ground_truth"}],
        }],
    }), encoding="utf-8")

    def gen_create(**kw):
        msg = types.SimpleNamespace(content="Decision: yes\nX works [1].")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    gen = AnswerGenerator(
        client=types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=gen_create))),
        model="gpt-4o-mini",
    )
    traces_list, meta = rb.generate_from_rescore(str(rescore_file), gen, str(tmp_path), workers=2)
    assert len(traces_list) == 1 and meta["tau_safe"] == 0.45

    def judge_create(**kw):
        prompt = kw["messages"][0]["content"]
        if "atomic factual claims" in prompt:
            content = "X works."
        elif '"verdicts"' in prompt:
            content = json.dumps({"verdicts": [{"index": 1, "status": "SUPPORTED", "reasoning": ""}]})
        else:
            content = json.dumps({"attributions": []})
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=content))])

    judge = ClaimJudge(
        client=types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=judge_create))),
        model="gpt-4o",
    )
    blinding = rb.blind(traces_list, str(tmp_path), seed=1)
    traces = {t["pubid"]: t for t in traces_list}
    records = {"1": {"pubid": "1", "question": "Does X work?", "context": "ctx", "long_answer": "la", "final_decision": "yes"}}
    judged = rb.judge_all(judge, blinding, traces, records, str(tmp_path), pace=0, workers=2, reference_mode="gd_only")
    assert len(judged) == 2
