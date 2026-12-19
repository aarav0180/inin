"""Contract tests for the policy-mapped evaluator catalog."""

import json
from pathlib import Path


CATALOG_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "shopease_eval"
    / "evaluator_catalog.json"
)


def load_catalog() -> dict:
    with CATALOG_PATH.open(encoding="utf-8") as catalog_file:
        return json.load(catalog_file)


def test_catalog_has_ten_unique_policy_mapped_evaluators() -> None:
    catalog = load_catalog()
    evaluators = catalog["evaluators"]
    evaluator_ids = [evaluator["id"] for evaluator in evaluators]

    assert catalog["policy_version"] == "3.2"
    assert len(evaluators) == 10
    assert len(evaluator_ids) == len(set(evaluator_ids))
    assert all(evaluator["policy_refs"] for evaluator in evaluators)


def test_catalog_covers_required_business_journeys() -> None:
    catalog = load_catalog()
    evaluator_ids = {evaluator["id"] for evaluator in catalog["evaluators"]}

    assert evaluator_ids == {
        "verification_and_privacy",
        "response_truthfulness",
        "cancellation_compliance",
        "standard_return_eligibility",
        "damaged_item_resolution",
        "refund_and_payment_handling",
        "exchange_compliance",
        "late_delivery_compensation",
        "escalation_appropriateness",
        "language_and_tone",
    }


def test_each_evaluator_defines_scope_and_uncertainty() -> None:
    catalog = load_catalog()

    for evaluator in catalog["evaluators"]:
        assert evaluator["version"]
        assert evaluator["business_risk"]
        assert evaluator["applies_when"]
        assert evaluator["not_applicable_when"]
        assert evaluator["insufficient_evidence_when"]
        assert evaluator["severity"] in {"critical", "high", "medium", "low"}
        assert evaluator["checks"]["deterministic"]
        assert evaluator["checks"]["language_assisted"]


def test_outcome_contract_never_treats_missing_evidence_as_pass() -> None:
    contract = load_catalog()["outcome_contract"]

    assert contract["statuses"] == [
        "PASS",
        "FAIL",
        "NOT_APPLICABLE",
        "INSUFFICIENT_EVIDENCE",
        "ERROR",
    ]
    assert "never treated as PASS" in contract["rules"]["INSUFFICIENT_EVIDENCE"]
    assert "never treated as PASS" in contract["rules"]["ERROR"]
    assert "evidence_refs" in contract["result_fields"]
