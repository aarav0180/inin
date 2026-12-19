"""Regression checks for the reproducible preliminary Step 7 trace analysis."""

import csv
import json
from hashlib import sha256
from pathlib import Path

from shopease_eval.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_step7_report_counts_match_full_dataset_trace_run(tmp_path):
    source = ROOT / "conversations.jsonl"
    assert sha256(source.read_bytes()).hexdigest() == (
        "228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad"
    )
    output = tmp_path / "trace-run"

    assert main(["--input", str(source), "--output-dir", str(output)]) == 0
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    results = [
        json.loads(line)
        for line in (output / "results.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    trace_counts = summary["evaluators"]["trace_integrity"]["status_counts"]
    assert summary["conversation_count"] == 200
    assert summary["evaluator_count"] == 10
    assert summary["result_count"] == 2000
    assert trace_counts == {
        "PASS": 185,
        "FAIL": 0,
        "NOT_APPLICABLE": 12,
        "INSUFFICIENT_EVIDENCE": 3,
        "ERROR": 0,
    }
    incomplete = {
        item["conversation_id"]: item
        for item in results
        if item["evaluator_id"] == "trace_integrity" and item["status"] == "INSUFFICIENT_EVIDENCE"
    }
    assert set(incomplete) == {"conv_0051", "conv_0090", "conv_0175"}
    assert all(item["reason_codes"] == ["tool_call_without_result"] for item in incomplete.values())
    assert all(item["evidence_refs"][0]["message_index"] == 3 for item in incomplete.values())
    assert not any(item["status"] == "ERROR" for item in results)


def test_step8_comparison_sample_is_first_40_locked_holdout_ids():
    with (ROOT / "docs" / "annotation_sample.csv").open(encoding="utf-8", newline="") as stream:
        frozen_rows = list(csv.DictReader(stream))
    with (ROOT / "docs" / "model_comparison_sample.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        comparison_rows = list(csv.DictReader(stream))

    expected = [row for row in frozen_rows if row["split"] == "holdout"][:40]
    assert len(comparison_rows) == 40
    assert len({row["conversation_id"] for row in comparison_rows}) == 40
    assert [row["conversation_id"] for row in comparison_rows] == [
        row["conversation_id"] for row in expected
    ]
    assert [int(row["sample_order"]) for row in comparison_rows] == list(range(1, 41))
    assert {row["dataset_sha256"] for row in comparison_rows} == {
        "228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad"
    }
