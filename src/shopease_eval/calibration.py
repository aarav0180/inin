"""Human-review agreement and evaluator calibration reporting utilities."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from typing import Any

from .models import EvaluationStatus

VALID_STATUSES = frozenset(status.value for status in EvaluationStatus)
SPLITS = frozenset({"human_calibration", "holdout"})
GROUP_FIELDS = ("primary_intent", "customer_language", "bot_version", "end_reason")
REPORT_VERSION = "1.0"


class CalibrationInputError(ValueError):
    """Raised for malformed annotation, adjudication, or result input."""


def _read_csv(path: Path, *, required: set[str]) -> list[dict[str, str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None or not required.issubset(reader.fieldnames):
                raise CalibrationInputError(f"{path.name} is missing required columns")
            raw_rows = [
                row
                for row in reader
                if any(value.strip() for value in row.values() if isinstance(value, str))
            ]
            if any(
                None in row or any(not isinstance(value, str) for value in row.values())
                for row in raw_rows
            ):
                raise CalibrationInputError(f"{path.name} contains a malformed CSV row")
            rows = [dict(row) for row in raw_rows]
    except OSError as exc:
        raise CalibrationInputError(f"Unable to read {path.name}") from exc
    for row in rows:
        for key, value in row.items():
            row[key] = (value or "").strip()
    return rows


def _validate_status(row: dict[str, str], *, field: str = "status") -> None:
    if row.get(field) not in VALID_STATUSES:
        raise CalibrationInputError("An annotation contains an unknown status")
    if row.get("split") not in SPLITS:
        raise CalibrationInputError("Annotations must use a locked calibration or holdout split")
    if not row.get("conversation_id") or not row.get("evaluator_id"):
        raise CalibrationInputError("An annotation is missing its conversation or evaluator ID")


def _unique_rows(rows: list[dict[str, str]], *, include_annotator: bool) -> None:
    keys: set[tuple[str, ...]] = set()
    for row in rows:
        key = (row["conversation_id"], row["evaluator_id"])
        if include_annotator:
            key += (row.get("annotator_id", ""),)
            if not key[-1]:
                raise CalibrationInputError("An independent annotation is missing annotator_id")
        if key in keys:
            raise CalibrationInputError("Duplicate conversation/evaluator annotation row")
        keys.add(key)


def _wilson_interval(matches: int, count: int) -> tuple[float, float] | None:
    if count == 0:
        return None
    z = 1.959963984540054
    proportion = matches / count
    denominator = 1 + z * z / count
    center = (proportion + z * z / (2 * count)) / denominator
    margin = (
        z
        * math.sqrt(proportion * (1 - proportion) / count + z * z / (4 * count * count))
        / denominator
    )
    return round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4)


def _cohen_kappa(left: list[str], right: list[str]) -> float | None:
    if not left:
        return None
    observed = sum(a == b for a, b in zip(left, right, strict=True)) / len(left)
    left_counts = Counter(left)
    right_counts = Counter(right)
    labels = VALID_STATUSES
    expected = sum(left_counts[label] * right_counts[label] for label in labels) / (len(left) ** 2)
    if math.isclose(expected, 1.0):
        return None
    return round((observed - expected) / (1 - expected), 4)


def _agreement_metrics(gold: list[str], predicted: list[str]) -> dict[str, Any]:
    labels = sorted(VALID_STATUSES)
    confusion = {actual: {guess: 0 for guess in labels} for actual in labels}
    for actual, guess in zip(gold, predicted, strict=True):
        confusion[actual][guess] += 1
    count = len(gold)
    matches = sum(actual == guess for actual, guess in zip(gold, predicted, strict=True))
    per_status: dict[str, dict[str, float | int]] = {}
    present_labels: list[str] = []
    for status in labels:
        true_positive = confusion[status][status]
        support = sum(confusion[status].values())
        predicted_count = sum(confusion[actual][status] for actual in labels)
        if support:
            present_labels.append(status)
        precision = true_positive / predicted_count if predicted_count else 0.0
        recall = true_positive / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_status[status] = {
            "support": support,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
    macro_f1 = (
        sum(per_status[status]["f1"] for status in present_labels) / len(present_labels)
        if present_labels
        else None
    )
    interval = _wilson_interval(matches, count)
    return {
        "count": count,
        "exact_agreement": round(matches / count, 4) if count else None,
        "exact_agreement_95_wilson": list(interval) if interval else None,
        "macro_f1_over_statuses_present_in_gold": round(macro_f1, 4)
        if macro_f1 is not None
        else None,
        "per_status": per_status,
        "confusion_matrix_gold_rows_predicted_columns": confusion,
    }


def _human_human_agreement(rows: list[dict[str, str]]) -> dict[str, Any]:
    by_item: dict[tuple[str, str, str], dict[str, str]] = defaultdict(dict)
    for row in rows:
        if row["split"] == "human_calibration":
            by_item[(row["conversation_id"], row["evaluator_id"], row["split"])][
                row["annotator_id"]
            ] = row["status"]
    pairs: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"left": [], "right": []})
    for labels in by_item.values():
        for left_id, right_id in combinations(sorted(labels), 2):
            pair_name = f"{left_id} vs {right_id}"
            pair = pairs[pair_name]
            # Keep a paired observation only when both reviewers labeled the same item.
            pair["left"].append(labels[left_id])
            pair["right"].append(labels[right_id])
    report: dict[str, Any] = {}
    total_left: list[str] = []
    total_right: list[str] = []
    for pair_name, pair in pairs.items():
        count = len(pair["left"])
        agreement = sum(a == b for a, b in zip(pair["left"], pair["right"], strict=True))
        report[pair_name] = {
            "count": count,
            "exact_agreement": round(agreement / count, 4) if count else None,
            "cohen_kappa": _cohen_kappa(pair["left"], pair["right"]),
        }
        total_left.extend(pair["left"])
        total_right.extend(pair["right"])
    overall_count = len(total_left)
    overall_matches = sum(a == b for a, b in zip(total_left, total_right, strict=True))
    report["overall_reviewer_pair_comparisons"] = {
        "count": overall_count,
        "exact_agreement": round(overall_matches / overall_count, 4) if overall_count else None,
        "cohen_kappa": _cohen_kappa(total_left, total_right),
    }
    return report


def build_calibration_report(
    *,
    annotations: list[dict[str, str]],
    adjudications: list[dict[str, str]],
    model_results: list[dict[str, Any]],
    holdout_frozen_version: str | None = None,
    dataset_sha256: str = "228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad",
    sampling_protocol_version: str = "shopease-v1",
) -> dict[str, Any]:
    for row in annotations:
        _validate_status(row)
        if not row.get("annotator_id"):
            raise CalibrationInputError("An independent annotation is missing annotator_id")
    for row in adjudications:
        _validate_status(row)
    _unique_rows(annotations, include_annotator=True)
    _unique_rows(adjudications, include_annotator=False)

    allow_holdout = bool(holdout_frozen_version)
    usable_adjudications = [
        row
        for row in adjudications
        if row["split"] == "human_calibration" or (allow_holdout and row["split"] == "holdout")
    ]
    result_index: dict[tuple[str, str], dict[str, Any]] = {}
    for result in model_results:
        key = (str(result.get("conversation_id", "")), str(result.get("evaluator_id", "")))
        if not all(key):
            raise CalibrationInputError(
                "A machine result is missing its conversation or evaluator ID"
            )
        if key in result_index:
            raise CalibrationInputError("Duplicate machine result for a conversation and evaluator")
        if result.get("status") not in VALID_STATUSES:
            raise CalibrationInputError("A machine result contains an unknown status")
        result_index[key] = result

    annotations_by_item: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in annotations:
        if row["split"] == "human_calibration":
            annotations_by_item[(row["conversation_id"], row["evaluator_id"])].append(row)

    agreements_by_split: dict[str, Any] = {}
    for split in ("human_calibration", "holdout"):
        if split == "holdout" and not allow_holdout:
            continue
        selected = [row for row in usable_adjudications if row["split"] == split]
        joined = [
            (row, result_index[(row["conversation_id"], row["evaluator_id"])])
            for row in selected
            if (row["conversation_id"], row["evaluator_id"]) in result_index
        ]
        by_evaluator: dict[str, list[tuple[dict[str, str], dict[str, Any]]]] = defaultdict(list)
        by_group: dict[str, dict[str, list[tuple[str, str]]]] = defaultdict(
            lambda: defaultdict(list)
        )
        for adjudication, result in joined:
            evaluator_id = adjudication["evaluator_id"]
            by_evaluator[evaluator_id].append((adjudication, result))
            for field in GROUP_FIELDS:
                group_value = adjudication.get(field, "")
                if group_value:
                    by_group[field][group_value].append((adjudication["status"], result["status"]))
        evaluator_metrics: dict[str, Any] = {}
        for evaluator_id, pairs in sorted(by_evaluator.items()):
            evaluator_metrics[evaluator_id] = _agreement_metrics(
                [row["status"] for row, _ in pairs],
                [result["status"] for _, result in pairs],
            )
            evaluator_metrics[evaluator_id]["evaluator_versions"] = sorted(
                {str(result.get("evaluator_version", "unknown")) for _, result in pairs}
            )
            evaluator_metrics[evaluator_id]["prompt_versions"] = sorted(
                {
                    str(result.get("model_metadata", {}).get("prompt_version", "unknown"))
                    for _, result in pairs
                }
            )
        subgroup_metrics = {
            field: {
                value: _agreement_metrics(
                    [actual for actual, _ in pairs], [predicted for _, predicted in pairs]
                )
                for value, pairs in sorted(grouped.items())
            }
            for field, grouped in by_group.items()
        }
        agreements_by_split[split] = {
            "adjudicated_count": len(selected),
            "matched_machine_result_count": len(joined),
            "unmatched_adjudication_count": len(selected) - len(joined),
            "by_evaluator": evaluator_metrics,
            "descriptive_subgroups": subgroup_metrics,
        }

    return {
        "report_version": REPORT_VERSION,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "dataset_sha256": dataset_sha256,
        "sampling_protocol_version": sampling_protocol_version,
        "policy_versions": sorted(
            {
                row["policy_version"]
                for row in annotations + adjudications
                if row.get("policy_version")
            }
        ),
        "rubric_versions": sorted(
            {
                row["rubric_version"]
                for row in annotations + adjudications
                if row.get("rubric_version")
            }
        ),
        "holdout_included": allow_holdout,
        "holdout_frozen_version": holdout_frozen_version,
        "human_human_calibration_agreement": _human_human_agreement(annotations),
        "machine_vs_adjudicated": agreements_by_split,
        "interpretation": (
            "Metrics describe only submitted labels and matched machine results. "
            "No labels or scores are inferred for missing records."
        ),
    }


def _load_results(path: Path) -> list[dict[str, Any]]:
    try:
        results: list[dict[str, Any]] = []
        with path.open(encoding="utf-8") as file:
            for line_number, line in enumerate(file, 1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise CalibrationInputError(
                        f"Machine results contain invalid JSON on line {line_number}"
                    ) from exc
                if not isinstance(item, dict):
                    raise CalibrationInputError(
                        f"Machine result on line {line_number} is not an object"
                    )
                results.append(item)
        return results
    except OSError as exc:
        raise CalibrationInputError(f"Unable to read {path.name}") from exc


def _report_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Human Calibration Report",
        "",
        f"Generated (UTC): `{report['generated_at_utc']}`",
        f"Holdout included: `{str(report['holdout_included']).lower()}`",
        "",
        "These metrics use only supplied human annotations, adjudications, and "
        "matched evaluator results.",
        "No labels or scores are inferred for missing records.",
        "",
        "## Reviewer agreement (human_calibration only)",
        "",
        "| Reviewer pair | Items | Exact agreement | Cohen's kappa |",
        "|---|---:|---:|---:|",
    ]
    pair_report = report["human_human_calibration_agreement"]
    pairs = [
        (name, value)
        for name, value in pair_report.items()
        if name != "overall_reviewer_pair_comparisons"
    ]
    if pairs:
        for name, metrics in pairs:
            lines.append(
                f"| {name} | {metrics['count']} | {metrics['exact_agreement']} | "
                f"{metrics['cohen_kappa']} |"
            )
    else:
        lines.append("| No paired independent annotations | 0 | not measured | not measured |")
    overall = pair_report["overall_reviewer_pair_comparisons"]
    overall_agreement = (
        overall["exact_agreement"] if overall["exact_agreement"] is not None else "not measured"
    )
    overall_kappa = overall["cohen_kappa"] if overall["cohen_kappa"] is not None else "not measured"
    lines.append(
        f"| **Overall comparisons** | **{overall['count']}** | "
        f"**{overall_agreement}** | **{overall_kappa}** |"
    )
    lines.extend(["", "## Evaluator agreement with adjudicated human labels", ""])
    if not any(
        section["matched_machine_result_count"]
        for section in report["machine_vs_adjudicated"].values()
    ):
        lines.extend(
            [
                "No adjudicated human labels matched machine results. "
                "Performance metrics are not computed.",
                "Collect independent annotations and adjudications before reporting "
                "evaluator performance.",
                "Holdout remains excluded unless the frozen version is explicitly supplied.",
                "",
            ]
        )
        return "\n".join(lines)
    for split, section in report["machine_vs_adjudicated"].items():
        lines.extend(
            [
                f"### {split}",
                "",
                f"Matched {section['matched_machine_result_count']} of "
                f"{section['adjudicated_count']} adjudicated records.",
                "",
                "| Evaluator | N | Exact agreement (95% Wilson CI) | Macro-F1 | Versions |",
                "|---|---:|---|---:|---|",
            ]
        )
        for evaluator_id, metrics in section["by_evaluator"].items():
            interval = metrics["exact_agreement_95_wilson"]
            ci = f"{interval[0]}–{interval[1]}" if interval else "not measured"
            lines.append(
                f"| `{evaluator_id}` | {metrics['count']} | {metrics['exact_agreement']} ({ci}) | "
                f"{metrics['macro_f1_over_statuses_present_in_gold']} | "
                f"{', '.join(metrics['evaluator_versions'])} |"
            )
        lines.append("")
    return "\n".join(lines)


def write_report(report: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise FileExistsError("calibration output directory is not empty")
    (output_dir / "calibration.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "calibration.md").write_text(_report_markdown(report), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shopease-calibrate",
        description="Compare independent human labels, adjudications, and evaluator results.",
    )
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--adjudications", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True, help="evaluator results.jsonl")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--holdout-frozen-version",
        help="explicitly unlock holdout metrics after evaluator/prompt versions are frozen",
    )
    parser.add_argument(
        "--dataset-sha256",
        default="228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad",
    )
    parser.add_argument("--sampling-protocol-version", default="shopease-v1")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        annotations = _read_csv(
            args.annotations,
            required={"conversation_id", "split", "evaluator_id", "annotator_id", "status"},
        )
        adjudications = _read_csv(
            args.adjudications,
            required={"conversation_id", "split", "evaluator_id", "status"},
        )
        report = build_calibration_report(
            annotations=annotations,
            adjudications=adjudications,
            model_results=_load_results(args.results),
            holdout_frozen_version=args.holdout_frozen_version,
            dataset_sha256=args.dataset_sha256,
            sampling_protocol_version=args.sampling_protocol_version,
        )
        write_report(report, args.output_dir)
    except (CalibrationInputError, FileExistsError) as exc:
        print(f"Calibration error: {exc}", file=sys.stderr)
        return 2
    except OSError:
        print("Calibration error: unable to write report files", file=sys.stderr)
        return 2
    print(f"Calibration report written to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
