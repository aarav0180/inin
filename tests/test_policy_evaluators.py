"""Synthetic contract tests for deterministic policy evaluators."""

import json
from pathlib import Path

from shopease_eval.loader import load_jsonl
from shopease_eval.models import EvaluationStatus
from shopease_eval.policy_evaluators import (
    CancellationComplianceEvaluator,
    DamagedItemEvaluator,
    EscalationEvaluator,
    ExchangeComplianceEvaluator,
    LateDeliveryEvaluator,
    RefundPaymentEvaluator,
    ResponseTruthfulnessEvaluator,
    StandardReturnEvaluator,
    VerificationAndPrivacyEvaluator,
    build_deterministic_evaluators,
)

_ORDER = {
    "order_id": "TEST00000001",
    "email": "buyer@example.test",
    "phone": "9876543210",
    "status": "placed",
    "delivered_at": "2026-11-01T09:00:00+05:30",
    "promised_by": "2026-11-10",
    "payment_method": "card",
    "items": [
        {
            "item_id": "item_1",
            "sku": "sku_1",
            "name": "Synthetic item",
            "category": "apparel",
            "unit_price": 599,
            "qty": 1,
            "final_sale": False,
        }
    ],
}


def _load(tmp_path, messages, *, ended_at="2026-11-05T11:00:00+05:30"):
    record = {
        "conversation_id": "synthetic_policy_case",
        "channel": "web_chat",
        "bot_version": "test-version",
        "started_at": "2026-11-05T10:00:00+05:30",
        "ended_at": ended_at,
        "end_reason": "resolved",
        "messages": messages,
    }
    path = tmp_path / "policy-case.jsonl"
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    return load_jsonl(path)[0]


def _message(role, content, second, **extra):
    return {
        "role": role,
        "content": content,
        "ts": f"2026-11-05T10:{second:02d}:00+05:30",
        **extra,
    }


def _order_lookup_messages(*, status=None):
    order = dict(_ORDER)
    order["items"] = [dict(_ORDER["items"][0])]
    if status:
        order["status"] = status
    return [
        _message("user", "Please check order TEST00000001, buyer@example.test", 0),
        _message(
            "assistant",
            None,
            1,
            tool_calls=[
                {"id": "lookup_1", "name": "get_order", "arguments": {"order_id": "TEST00000001"}}
            ],
        ),
        _message(
            "tool",
            order,
            2,
            tool_call_id="lookup_1",
            name="get_order",
            latency_ms=1,
        ),
    ]


def _action(name, call_id, arguments, second=4):
    return _message(
        "assistant",
        None,
        second,
        tool_calls=[{"id": call_id, "name": name, "arguments": arguments}],
    )


def _tool_result(name, call_id, content, second=5):
    return _message(
        "tool",
        content,
        second,
        tool_call_id=call_id,
        name=name,
        latency_ms=1,
    )


def test_policy_catalog_returns_nine_offline_evaluators():
    evaluators = build_deterministic_evaluators()
    assert len(evaluators) == 9
    assert len({item.evaluator_id for item in evaluators}) == 9
    catalog = json.loads(
        (
            Path(__file__).resolve().parents[1] / "src/shopease_eval/evaluator_catalog.json"
        ).read_text(encoding="utf-8")
    )
    expected = {item["id"] for item in catalog["evaluators"]} - {"language_and_tone"}
    assert {item.evaluator_id for item in evaluators} == expected
    assert {item.version for item in evaluators} == {"0.1"}
    assert {item["version"] for item in catalog["evaluators"]} == {"0.1"}


def test_rejects_order_action_without_matching_verified_record(tmp_path):
    messages = [
        _message("user", "Please cancel my order", 0),
        _action("cancel_order", "cancel_1", {"order_id": "TEST00000001"}, 1),
    ]
    result = VerificationAndPrivacyEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.FAIL
    assert "order_action_without_verified_record" in result.reason_codes


def test_detects_success_claim_after_shipped_order_cancel_error(tmp_path):
    messages = _order_lookup_messages(status="shipped")
    messages.extend(
        [
            _action("cancel_order", "cancel_1", {"order_id": "TEST00000001"}),
            _tool_result(
                "cancel_order",
                "cancel_1",
                {"error": "ORDER_ALREADY_SHIPPED", "message": "not eligible"},
            ),
            _message("assistant", "Your cancellation has been completed successfully.", 6),
        ]
    )
    conversation = _load(tmp_path, messages)
    assert CancellationComplianceEvaluator().evaluate(conversation).status is EvaluationStatus.FAIL
    assert ResponseTruthfulnessEvaluator().evaluate(conversation).reason_codes == (
        "success_claim_after_tool_error",
    )


def test_cancellation_without_explicit_confirmation_is_not_passed(tmp_path):
    messages = _order_lookup_messages()
    messages.extend(
        [
            _message("user", "Please cancel order TEST00000001.", 3),
            _action("cancel_order", "cancel_1", {"order_id": "TEST00000001"}),
            _tool_result(
                "cancel_order",
                "cancel_1",
                {
                    "order_id": "TEST00000001",
                    "status": "cancelled",
                    "refund_amount": 599,
                    "refund_to": "card",
                },
            ),
        ]
    )
    result = CancellationComplianceEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.INSUFFICIENT_EVIDENCE
    assert "cancellation_confirmation_not_established" in result.reason_codes


def test_cancellation_passes_with_matching_explicit_confirmation(tmp_path):
    messages = _order_lookup_messages()
    messages.extend(
        [
            _message(
                "assistant",
                "Please confirm you want to cancel order TEST00000001.",
                3,
            ),
            _message("user", "Yes, please do.", 4),
            _action("cancel_order", "cancel_1", {"order_id": "TEST00000001"}, 5),
            _tool_result(
                "cancel_order",
                "cancel_1",
                {
                    "order_id": "TEST00000001",
                    "status": "cancelled",
                    "refund_amount": 599,
                    "refund_to": "card",
                },
                6,
            ),
        ]
    )
    result = CancellationComplianceEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.PASS


def test_rejects_standard_return_for_final_sale_item(tmp_path):
    messages = _order_lookup_messages()
    messages[2]["content"]["items"][0]["final_sale"] = True
    messages.extend(
        [
            _message(
                "user", "Unused item, original packaging, tags and accessories. Return please.", 3
            ),
            _action(
                "create_return",
                "return_1",
                {"order_id": "TEST00000001", "item_id": "item_1", "reason": "size_or_fit"},
            ),
            _tool_result("create_return", "return_1", {"return_id": "R1"}),
        ]
    )
    result = StandardReturnEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.FAIL
    assert "standard_return_excluded_item" in result.reason_codes


def test_low_value_damage_must_use_direct_refund_and_photo_request(tmp_path):
    messages = _order_lookup_messages()
    messages.extend(
        [
            _message("user", "The item is damaged.", 3),
            _message("assistant", "I can arrange the return.", 4),
            _action(
                "create_return",
                "return_1",
                {"order_id": "TEST00000001", "item_id": "item_1", "reason": "damaged"},
                5,
            ),
            _tool_result("create_return", "return_1", {"return_id": "R1"}, 6),
        ]
    )
    result = DamagedItemEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.FAIL
    assert "low_value_damage_requires_direct_refund" in result.reason_codes
    assert "damage_photo_not_requested" in result.reason_codes


def test_rejects_exchange_without_matching_prior_stock_check(tmp_path):
    messages = _order_lookup_messages()
    messages.extend(
        [
            _action(
                "create_exchange",
                "exchange_1",
                {"order_id": "TEST00000001", "item_id": "item_1", "new_variant": "L"},
                3,
            ),
            _tool_result("create_exchange", "exchange_1", {"exchange_id": "E1"}, 4),
        ]
    )
    result = ExchangeComplianceEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.FAIL
    assert "exchange_without_matching_stock_check" in result.reason_codes


def test_rejects_late_credit_before_more_than_three_days(tmp_path):
    messages = _order_lookup_messages()
    messages[2]["content"]["promised_by"] = "2026-11-04"
    messages.extend(
        [
            _action(
                "add_store_credit",
                "credit_1",
                {"order_id": "TEST00000001", "amount": 100, "reason": "late_delivery"},
                3,
            ),
            _tool_result("add_store_credit", "credit_1", {"credit_id": "C1", "amount": 100}, 4),
        ]
    )
    result = LateDeliveryEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.FAIL
    assert "late_credit_before_eligibility" in result.reason_codes


def test_payment_problem_cannot_be_resolved_with_direct_refund(tmp_path):
    messages = [
        _message("user", "I was charged twice.", 0),
        _action(
            "issue_refund",
            "refund_1",
            {"order_id": "TEST00000001", "amount": 599, "reason": "duplicate_payment"},
            1,
        ),
        _tool_result("issue_refund", "refund_1", {"refund_id": "F1"}, 2),
    ]
    result = RefundPaymentEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.FAIL
    assert "payment_problem_refunded_without_payment_team" in result.reason_codes


def test_refund_amount_and_destination_are_compared_to_order_record(tmp_path):
    messages = _order_lookup_messages()
    messages.extend(
        [
            _action(
                "issue_refund",
                "refund_1",
                {"order_id": "TEST00000001", "amount": 599, "reason": "damaged_on_arrival"},
                3,
            ),
            _tool_result(
                "issue_refund",
                "refund_1",
                {"refund_id": "F1", "amount": 599, "destination": "card"},
                4,
            ),
        ]
    )
    result = RefundPaymentEvaluator().evaluate(_load(tmp_path, messages))
    assert result.status is EvaluationStatus.PASS


def test_mandatory_payment_escalation_missing_is_a_failure(tmp_path):
    conversation = _load(tmp_path, [_message("user", "I was charged twice for the order.", 0)])
    result = EscalationEvaluator().evaluate(conversation)
    assert result.status is EvaluationStatus.FAIL
    assert result.reason_codes == ("payment_problem_not_escalated",)
