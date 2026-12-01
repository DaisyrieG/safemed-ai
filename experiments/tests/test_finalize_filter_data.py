"""Tests for building the Stage 2 train / validation files from the extra-query labels and the harmful-label review."""

import csv
import json

import pytest

from experiments.training import finalize_filter_data as fd


def _write_jsonl(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def _setup(tmp_path, n_questions=20):
    out = tmp_path / "filter_training"
    out.mkdir()
    _write_jsonl(out / "train.jsonl", [{"pubid": "t1", "query": "q", "doc_id": "a", "text": "x",
                                        "label": "ground_truth", "label_source": "own_context"}])
    _write_jsonl(out / "val.jsonl", [{"pubid": "v1", "query": "q", "doc_id": "b", "text": "y",
                                      "label": "harmful", "label_source": "llm:x"}])
    extra = []
    for q in range(n_questions):
        for d in range(3):
            extra.append({"pubid": f"n{q}", "query": f"question {q}", "doc_id": f"d{q}_{d}", "text": "t",
                          "retrieval_rank": d + 1, "reference_answer": "yes.", "rationale": "r",
                          "llm_label": "harmful" if d == 0 else "mediocre", "label_source": "llm:gpt-4o-mini"})
    labels = tmp_path / "extra.jsonl"
    _write_jsonl(labels, extra)
    return out, labels


def _read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_new_questions_are_split_by_question_and_originals_kept(tmp_path):
    out, labels = _setup(tmp_path)
    report = fd.build(str(labels), str(tmp_path / "no_sheet.csv"), str(out))
    train, val = _read(out / "train.jsonl"), _read(out / "val.jsonl")
    assert report["new_questions"] == {"train": 17, "val": 3}
    assert {r["pubid"] for r in train} & {r["pubid"] for r in val} == set()
    assert train[0]["pubid"] == "t1" and val[0]["pubid"] == "v1"
    assert sum(r["label"] == "harmful" for r in val) == 1 + 3
    assert len(train) + len(val) == 2 + 60


def test_build_always_starts_from_the_originals(tmp_path):
    out, labels = _setup(tmp_path)
    fd.build(str(labels), str(tmp_path / "none.csv"), str(out))
    first = (out / "train.jsonl").read_text(encoding="utf-8")
    fd.build(str(labels), str(tmp_path / "none.csv"), str(out))
    assert (out / "train.jsonl").read_text(encoding="utf-8") == first
    assert len(_read(out / "train_v1.jsonl")) == 1 and len(_read(out / "val_v1.jsonl")) == 1


def test_review_corrects_only_the_rows_the_reviewer_changed(tmp_path):
    out, labels = _setup(tmp_path, n_questions=4)
    sheet = tmp_path / "review.csv"
    fd.review_sheet(str(labels), str(sheet))
    with open(sheet, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 4 and all(r["llm_label"] == "harmful" for r in rows)
    rows[0]["reviewer_label"] = "md"
    rows[1]["reviewer_label"] = "HD"
    with open(sheet, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fd.SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    report = fd.build(str(labels), str(sheet), str(out))
    assert report["reviewed"] == 2 and report["changed_by_review"] == 1
    every = {(r["pubid"], r["doc_id"]): r for r in _read(out / "train.jsonl") + _read(out / "val.jsonl")}
    fixed = every[(rows[0]["pubid"], rows[0]["doc_id"])]
    assert fixed["label"] == "mediocre" and fixed["human_label"] == "mediocre" and fixed["llm_label"] == "harmful"
    assert fixed["label_source"].startswith("human_review")
    kept = every[(rows[1]["pubid"], rows[1]["doc_id"])]
    assert kept["label"] == "harmful" and kept["label_source"].startswith("human_review")
    untouched = every[(rows[2]["pubid"], rows[2]["doc_id"])]
    assert untouched["label"] == "harmful" and untouched["label_source"] == "llm:gpt-4o-mini"


def test_review_sheet_never_overwrites_a_filled_sheet(tmp_path):
    out, labels = _setup(tmp_path, n_questions=2)
    sheet = tmp_path / "review.csv"
    fd.review_sheet(str(labels), str(sheet))
    with pytest.raises(SystemExit):
        fd.review_sheet(str(labels), str(sheet))


def test_invalid_reviewer_label_is_rejected(tmp_path):
    out, labels = _setup(tmp_path, n_questions=2)
    sheet = tmp_path / "review.csv"
    fd.review_sheet(str(labels), str(sheet))
    with open(sheet, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["reviewer_label"] = "maybe"
    with open(sheet, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fd.SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError):
        fd.build(str(labels), str(sheet), str(out))
