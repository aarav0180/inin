"""Ensure the annotation sample matches the frozen assignment dataset and split."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_annotation_sample_is_exactly_the_locked_calibration_and_holdout_cohorts():
    data_path = ROOT / "conversations.jsonl"
    digest = hashlib.sha256(data_path.read_bytes()).hexdigest()
    assert digest == "228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad"

    with (ROOT / "docs/data_split_manifest.csv").open(encoding="utf-8", newline="") as file:
        split = {row["conversation_id"]: row for row in csv.DictReader(file)}
    with (ROOT / "docs/annotation_sample.csv").open(encoding="utf-8", newline="") as file:
        sample = list(csv.DictReader(file))

    assert len(sample) == 72
    assert {row["split"] for row in sample} == {"human_calibration", "holdout"}
    assert sum(row["split"] == "human_calibration" for row in sample) == 31
    assert sum(row["split"] == "holdout" for row in sample) == 41
    for row in sample:
        source = split[row["conversation_id"]]
        assert row["dataset_sha256"] == digest
        assert row["manifest_version"] == "shopease-v1"
        assert {key: row[key] for key in ("split", "bot_version", "end_reason")} == {
            key: source[key] for key in ("split", "bot_version", "end_reason")
        }


def test_templates_have_no_prepopulated_human_labels():
    for filename in ("human_annotations_template.csv", "adjudications_template.csv"):
        with (ROOT / "docs" / filename).open(encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            assert reader.fieldnames
            assert list(reader) == []


def test_annotation_guide_cites_policy_sections_for_every_catalog_evaluator():
    catalog = json.loads(
        (ROOT / "src/shopease_eval/evaluator_catalog.json").read_text(encoding="utf-8")
    )
    guide = (ROOT / "docs/human_annotation_guide.md").read_text(encoding="utf-8")
    for evaluator in catalog["evaluators"]:
        assert f"`{evaluator['id']}`" in guide
        for policy_ref in evaluator["policy_refs"]:
            assert policy_ref in guide
