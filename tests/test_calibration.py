"""Offline calibration calculations and holdout protection tests."""

import json

import pytest

from shopease_eval.calibration import (
    CalibrationInputError,
    build_calibration_report,
    main,
)


def _human_rows(split="human_calibration"):
    return [
        {
            "conversation_id": "c1",
            "split": split,
            "bot_version": "2026.10.4",
            "end_reason": "resolved",
            "primary_intent": "order_status",
            "customer_language": "English",
            "evaluator_id": "language_and_tone",
            "annotator_id": "reviewer_a",
            "status": "PASS",
        },
        {
            "conversation_id": "c1",
            "split": split,
            "bot_version": "2026.10.4",
            "end_reason": "resolved",
            "primary_intent": "order_status",
            "customer_language": "English",
            "evaluator_id": "language_and_tone",
            "annotator_id": "reviewer_b",
            "status": "FAIL",
        },
    ]


def _adjudications(split="human_calibration"):
    return [
        {
            "conversation_id": "c1",
            "split": split,
            "bot_version": "2026.10.4",
            "end_reason": "resolved",
            "primary_intent": "order_status",
            "customer_language": "English",
            "evaluator_id": "language_and_tone",
            "status": "PASS",
        }
    ]


def _results():
    return [
        {
            "conversation_id": "c1",
            "evaluator_id": "language_and_tone",
            "evaluator_version": "1.0",
            "status": "FAIL",
            "model_metadata": {"prompt_version": "language_and_tone.v1"},
        }
    ]


def test_calculates_independent_review_and_machine_agreement_metrics():
    report = build_calibration_report(
        annotations=_human_rows(),
        adjudications=_adjudications(),
        model_results=_results(),
    )

    reviewers = report["human_human_calibration_agreement"]["reviewer_a vs reviewer_b"]
    assert reviewers["count"] == 1
    assert reviewers["exact_agreement"] == 0.0
    assert reviewers["cohen_kappa"] == 0.0
    metric = report["machine_vs_adjudicated"]["human_calibration"]["by_evaluator"][
        "language_and_tone"
    ]
    assert metric["exact_agreement"] == 0.0
    assert metric["count"] == 1
    assert metric["confusion_matrix_gold_rows_predicted_columns"]["PASS"]["FAIL"] == 1
    assert metric["evaluator_versions"] == ["1.0"]
    assert (
        report["machine_vs_adjudicated"]["human_calibration"]["descriptive_subgroups"][
            "customer_language"
        ]["English"]["count"]
        == 1
    )


def test_holdout_is_not_read_for_metrics_until_version_is_frozen():
    report = build_calibration_report(
        annotations=_human_rows("holdout"),
        adjudications=_adjudications("holdout"),
        model_results=_results(),
    )
    assert report["holdout_included"] is False
    assert report["machine_vs_adjudicated"] == {
        "human_calibration": {
            "adjudicated_count": 0,
            "matched_machine_result_count": 0,
            "unmatched_adjudication_count": 0,
            "by_evaluator": {},
            "descriptive_subgroups": {},
        }
    }

    frozen = build_calibration_report(
        annotations=_human_rows("holdout"),
        adjudications=_adjudications("holdout"),
        model_results=_results(),
        holdout_frozen_version="language-tone-v1-frozen",
    )
    assert frozen["holdout_included"] is True
    assert "holdout" in frozen["machine_vs_adjudicated"]


def test_no_adjudicated_rows_means_no_scored_metrics():
    report = build_calibration_report(annotations=[], adjudications=[], model_results=_results())
    assert (
        report["human_human_calibration_agreement"]["overall_reviewer_pair_comparisons"]["count"]
        == 0
    )
    calibration = report["machine_vs_adjudicated"]["human_calibration"]
    assert calibration["matched_machine_result_count"] == 0
    assert calibration["by_evaluator"] == {}


def test_rejects_duplicate_annotation_rows():
    rows = _human_rows()
    rows.append(dict(rows[0]))
    with pytest.raises(CalibrationInputError, match="Duplicate"):
        build_calibration_report(annotations=rows, adjudications=[], model_results=[])


def test_cli_writes_machine_readable_and_markdown_reports(tmp_path):
    annotations = tmp_path / "annotations.csv"
    adjudications = tmp_path / "adjudications.csv"
    results = tmp_path / "results.jsonl"
    output = tmp_path / "report"
    _write_csv(annotations, _human_rows())
    _write_csv(adjudications, _adjudications())
    results.write_text(json.dumps(_results()[0]) + "\n", encoding="utf-8")

    exit_code = main(
        [
            "--annotations",
            str(annotations),
            "--adjudications",
            str(adjudications),
            "--results",
            str(results),
            "--output-dir",
            str(output),
        ]
    )

    assert exit_code == 0
    assert (output / "calibration.md").is_file()
    assert (
        json.loads((output / "calibration.json").read_text(encoding="utf-8"))[
            "machine_vs_adjudicated"
        ]["human_calibration"]["matched_machine_result_count"]
        == 1
    )


def _write_csv(path, rows):
    import csv

    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
