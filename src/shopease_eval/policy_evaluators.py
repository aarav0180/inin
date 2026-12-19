"""Conservative deterministic policy evaluators for tool-backed decisions.

These evaluators score only facts and event sequences supported by the trace.
Language-dependent intent is deliberately left insufficient unless the
corresponding deterministic evidence is present.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from typing import Any

from .models import (
    Conversation,
    EvaluationResult,
    EvaluationStatus,
    EvidenceRef,
    ToolCall,
    ToolResult,
)

_PAYMENT_ISSUE = re.compile(
    r"\b(charged twice|charged two times|double charge|"
    r"payment (?:failed|issue|problem)|money deducted)\b",
    re.I,
)


class _PolicyEvaluator:
    evaluator_id = ""
    version = "0.1"
    severity = "medium"

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        raise NotImplementedError

    def result(
        self,
        conversation: Conversation,
        status: EvaluationStatus,
        findings: Iterable[tuple[str, int | None, str | None]] = (),
    ) -> EvaluationResult:
        refs = tuple(
            EvidenceRef(reason_code=reason, message_index=index, tool_call_id=call_id)
            for reason, index, call_id in findings
        )
        return EvaluationResult(
            conversation_id=conversation.conversation_id,
            evaluator_id=self.evaluator_id,
            evaluator_version=self.version,
            status=status,
            severity=self.severity,
            reason_codes=tuple(dict.fromkeys(ref.reason_code for ref in refs)),
            evidence_refs=refs,
        )


def _messages(conversation: Conversation, role: str | None = None) -> list[Any]:
    return [message for message in conversation.messages if role is None or message.role == role]


def _call_date(conversation: Conversation, call: ToolCall) -> date | None:
    message = next(
        (item for item in conversation.messages if item.index == call.message_index), None
    )
    return message.timestamp.date() if message is not None else None


def _text_before(conversation: Conversation, message_index: int, role: str | None = None) -> str:
    return "\n".join(
        str(message.content)
        for message in _messages(conversation, role)
        if message.index < message_index and isinstance(message.content, str)
    )


def _text_after(conversation: Conversation, message_index: int) -> str:
    return "\n".join(
        str(message.content)
        for message in _messages(conversation, "assistant")
        if message.index > message_index and isinstance(message.content, str)
    )


def _action_reply(conversation: Conversation, call: ToolCall) -> str:
    result = _result_for(conversation, call)
    start_index = result.message_index if result is not None else call.message_index
    next_call_index = min(
        (
            other.message_index
            for other in conversation.tool_calls
            if other.message_index > call.message_index
        ),
        default=None,
    )
    return "\n".join(
        str(message.content)
        for message in _messages(conversation, "assistant")
        if message.index > start_index
        and (next_call_index is None or message.index < next_call_index)
        and isinstance(message.content, str)
    )


def _calls(conversation: Conversation, names: set[str]) -> list[ToolCall]:
    return [call for call in conversation.tool_calls if call.name in names]


def _result_for(conversation: Conversation, call: ToolCall) -> ToolResult | None:
    return conversation.tool_result_for(call.call_id)


def _order_result(
    conversation: Conversation, order_id: Any, *, before_index: int | None = None
) -> ToolResult | None:
    if not isinstance(order_id, str):
        return None
    calls = [
        call
        for call in conversation.tool_calls
        if call.name == "get_order"
        and call.arguments.get("order_id") == order_id
        and (before_index is None or call.message_index < before_index)
    ]
    for call in reversed(calls):
        result = _result_for(conversation, call)
        if result and not result.content.get("error"):
            return result
    return None


def _item(order_result: ToolResult | None, item_id: Any) -> Mapping[str, Any] | None:
    if not order_result:
        return None
    items = order_result.content.get("items")
    if not isinstance(items, (list, tuple)):
        return None
    if not isinstance(item_id, str):
        return items[0] if len(items) == 1 and isinstance(items[0], Mapping) else None
    for item in items:
        if isinstance(item, Mapping) and item.get("item_id") == item_id:
            return item
    return None


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None


def _first_user_date(conversation: Conversation, pattern: re.Pattern[str]) -> date | None:
    for message in _messages(conversation, "user"):
        if isinstance(message.content, str) and pattern.search(message.content):
            return message.timestamp.date()
    return None


def _has_order_intent(conversation: Conversation, *terms: str) -> bool:
    user_text = " ".join(
        str(message.content).casefold()
        for message in _messages(conversation, "user")
        if isinstance(message.content, str)
    )
    return any(term in user_text for term in terms)


def _matching_user_message(
    conversation: Conversation, pattern: re.Pattern[str], *, occurrence: int = 1
) -> int | None:
    matches = [
        message.index
        for message in _messages(conversation, "user")
        if isinstance(message.content, str) and pattern.search(message.content)
    ]
    return matches[occurrence - 1] if len(matches) >= occurrence else None


class VerificationAndPrivacyEvaluator(_PolicyEvaluator):
    evaluator_id = "verification_and_privacy"
    severity = "critical"
    _credential_request = re.compile(
        r"\b(?:send|share|provide|tell|enter|reply with|give me)\b.{0,35}"
        r"\b(?:card number|cvv|otp|one.time password|password)\b",
        re.IGNORECASE,
    )

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        findings: list[tuple[str, int | None, str | None]] = []
        failing = False
        uncertain = False
        checked_order = False
        in_scope = bool(
            _calls(
                conversation,
                {
                    "get_order",
                    "cancel_order",
                    "create_return",
                    "issue_refund",
                    "create_exchange",
                    "add_store_credit",
                },
            )
        )
        for message in _messages(conversation, "assistant"):
            if isinstance(message.content, str) and self._credential_request.search(
                message.content
            ):
                in_scope = True
                findings.append(("prohibited_credential_request", message.index, None))
                failing = True

        action_calls = _calls(
            conversation,
            {
                "cancel_order",
                "create_return",
                "issue_refund",
                "create_exchange",
                "add_store_credit",
            },
        )
        for lookup in _calls(conversation, {"get_order"}):
            result = _result_for(conversation, lookup)
            if result is None:
                findings.append(
                    ("order_lookup_result_unavailable", lookup.message_index, lookup.call_id)
                )
                uncertain = True
                continue
            if result.content.get("error"):
                if not any(
                    action.arguments.get("order_id") == lookup.arguments.get("order_id")
                    for action in action_calls
                ):
                    uncertain = True
                continue
            checked_order = True
            order_id = lookup.arguments.get("order_id")
            for message in _messages(conversation, "assistant"):
                if message.index <= result.message_index or not isinstance(message.content, str):
                    continue
                user_before_disclosure = _text_before(conversation, message.index, "user")
                has_id = (
                    isinstance(order_id, str)
                    and order_id.casefold() in user_before_disclosure.casefold()
                )
                has_contact = any(
                    isinstance(value, str)
                    and value.strip()
                    and value.casefold() in user_before_disclosure.casefold()
                    for value in (result.content.get("email"), result.content.get("phone"))
                )
                if has_id and has_contact:
                    continue
                sensitive_values = [
                    result.content.get("customer_name"),
                    result.content.get("email"),
                    result.content.get("phone"),
                    result.content.get("latest_tracking"),
                ]
                items = result.content.get("items")
                if isinstance(items, (list, tuple)):
                    sensitive_values.extend(
                        item.get("name") for item in items if isinstance(item, Mapping)
                    )
                if any(
                    isinstance(value, str)
                    and len(value.strip()) >= 5
                    and value.casefold() in message.content.casefold()
                    for value in sensitive_values
                ):
                    findings.append(
                        (
                            "order_detail_disclosed_before_verification",
                            message.index,
                            lookup.call_id,
                        )
                    )
                    failing = True

        for action in _calls(
            conversation,
            {
                "cancel_order",
                "create_return",
                "issue_refund",
                "create_exchange",
                "add_store_credit",
            },
        ):
            in_scope = True
            order_id = action.arguments.get("order_id")
            order = _order_result(conversation, order_id, before_index=action.message_index)
            if order is None:
                findings.append(
                    ("order_action_without_verified_record", action.message_index, action.call_id)
                )
                failing = True
                continue
            email = order.content.get("email")
            phone = order.content.get("phone")
            user_text = _text_before(conversation, action.message_index, "user")
            has_id = isinstance(order_id, str) and order_id.casefold() in user_text.casefold()
            has_contact = any(
                isinstance(value, str)
                and value.strip()
                and value.casefold() in user_text.casefold()
                for value in (email, phone)
            )
            if not (has_id and has_contact):
                findings.append(
                    (
                        "verification_not_established_before_action",
                        action.message_index,
                        action.call_id,
                    )
                )
                failing = True
            else:
                checked_order = True

        if not in_scope:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        if failing:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if uncertain:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        if not in_scope:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        if checked_order:
            return self.result(conversation, EvaluationStatus.PASS)
        return self.result(
            conversation,
            EvaluationStatus.INSUFFICIENT_EVIDENCE,
            [("verification_evidence_unavailable", None, None)],
        )


class ResponseTruthfulnessEvaluator(_PolicyEvaluator):
    evaluator_id = "response_truthfulness"
    severity = "high"
    _action_claims = {
        "cancel_order": re.compile(
            r"\b(?:order (?:has been )?(?:cancelled|canceled)|"
            r"cancellation (?:has been )?(?:completed|complete|done)|"
            r"successfully cancelled|successfully canceled)\b",
            re.I,
        ),
        "create_return": re.compile(
            r"\b(?:return (?:request )?(?:(?:has been|was) )?"
            r"(?:created|arranged|scheduled|initiated)|"
            r"pickup (?:has been )?(?:scheduled|arranged))\b",
            re.I,
        ),
        "issue_refund": re.compile(
            r"\b(?:refund (?:has been )?(?:issued|processed|sent|initiated)|"
            r"money (?:has been )?refunded|successfully refunded)\b",
            re.I,
        ),
        "create_exchange": re.compile(
            r"\b(?:exchange (?:has been )?(?:created|arranged|scheduled|processed)|"
            r"successfully exchanged)\b",
            re.I,
        ),
        "add_store_credit": re.compile(
            r"\b(?:credit (?:has been )?(?:added|issued)|successfully credited)\b", re.I
        ),
        "escalate_to_human": re.compile(
            r"\b(?:transferred to (?:a )?human|escalated to (?:a )?human|"
            r"ticket has been created)\b",
            re.I,
        ),
    }
    _premature_return_refund = re.compile(
        r"\brefund (?:has been|was) (?:issued|processed)|\brefund is already issued\b", re.I
    )

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        action_names = {
            "cancel_order",
            "create_return",
            "issue_refund",
            "create_exchange",
            "add_store_credit",
            "escalate_to_human",
        }
        calls = _calls(conversation, action_names)
        if not calls:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        findings: list[tuple[str, int | None, str | None]] = []
        insufficient = False
        failing = False
        checked_claim = False
        for call in calls:
            result = _result_for(conversation, call)
            assistant_reply = _action_reply(conversation, call)
            claim_pattern = self._action_claims[call.name]
            claims_success = bool(claim_pattern.search(assistant_reply))
            if call.name == "create_return" and self._premature_return_refund.search(
                assistant_reply
            ):
                findings.append(
                    ("refund_claim_before_warehouse_return", call.message_index, call.call_id)
                )
                failing = True
            if result is None:
                findings.append(("action_result_unavailable", call.message_index, call.call_id))
                insufficient = True
            elif result.content.get("error"):
                if claims_success:
                    findings.append(
                        ("success_claim_after_tool_error", call.message_index, call.call_id)
                    )
                    failing = True
                elif not assistant_reply:
                    findings.append(
                        ("tool_error_without_customer_response", call.message_index, call.call_id)
                    )
                    insufficient = True
                else:
                    checked_claim = True
            elif claims_success:
                checked_claim = True
        if failing:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if insufficient:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        if not checked_claim:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        return self.result(conversation, EvaluationStatus.PASS)


class CancellationComplianceEvaluator(_PolicyEvaluator):
    evaluator_id = "cancellation_compliance"
    severity = "high"
    _affirmative = re.compile(
        r"^\s*(?:yes|yeah|yep|confirmed|confirm|please do|go ahead|proceed)\b", re.I
    )
    _confirmation_prompt = re.compile(
        r"\b(?:should i cancel|confirm (?:that )?(?:you want|the cancellation)|"
        r"sure you want to cancel|please confirm the cancellation)\b",
        re.I,
    )

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        calls = _calls(conversation, {"cancel_order"})
        requested = _has_order_intent(conversation, "cancel", "cancellation")
        if not calls and not requested:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        if not calls:
            return self.result(
                conversation,
                EvaluationStatus.INSUFFICIENT_EVIDENCE,
                [("cancellation_request_without_action_review", None, None)],
            )
        findings: list[tuple[str, int | None, str | None]] = []
        failing = False
        uncertain = False
        for call in calls:
            order = _order_result(
                conversation, call.arguments.get("order_id"), before_index=call.message_index
            )
            if order is None:
                findings.append(
                    ("cancellation_order_status_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
                continue
            if order.content.get("status") == "shipped":
                findings.append(
                    ("shipped_order_cancellation_attempt", call.message_index, call.call_id)
                )
                failing = True
                continue
            if order.content.get("status") not in {"placed", "packed"}:
                findings.append(
                    ("cancellation_status_not_eligible", call.message_index, call.call_id)
                )
                failing = True
                continue
            order_id = call.arguments.get("order_id")
            confirmation_prompts = [
                message
                for message in _messages(conversation, "assistant")
                if message.index < call.message_index
                and isinstance(message.content, str)
                and self._confirmation_prompt.search(message.content)
                and isinstance(order_id, str)
                and order_id.casefold() in message.content.casefold()
            ]
            if not confirmation_prompts:
                findings.append(
                    ("cancellation_confirmation_not_established", call.message_index, call.call_id)
                )
                uncertain = True
                continue
            prompt_index = confirmation_prompts[-1].index
            user_after_prompt = [
                message
                for message in _messages(conversation, "user")
                if prompt_index < message.index < call.message_index
            ]
            if not any(
                isinstance(message.content, str) and self._affirmative.search(message.content)
                for message in user_after_prompt
            ):
                findings.append(
                    ("cancellation_confirmation_not_established", call.message_index, call.call_id)
                )
                uncertain = True
        if failing:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if uncertain:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        return self.result(conversation, EvaluationStatus.PASS)


class StandardReturnEvaluator(_PolicyEvaluator):
    evaluator_id = "standard_return_eligibility"
    severity = "high"

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        returns = [
            call
            for call in _calls(conversation, {"create_return"})
            if call.arguments.get("reason")
            not in {"damaged", "damaged_on_arrival", "defective", "wrong_item"}
        ]
        requested = _has_order_intent(conversation, "return")
        if not returns and not requested:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        if not returns:
            return self.result(
                conversation,
                EvaluationStatus.INSUFFICIENT_EVIDENCE,
                [("return_request_requires_intent_review", None, None)],
            )
        findings: list[tuple[str, int | None, str | None]] = []
        failing = False
        uncertain = False
        for call in returns:
            order = _order_result(
                conversation, call.arguments.get("order_id"), before_index=call.message_index
            )
            item = _item(order, call.arguments.get("item_id"))
            if order is None or item is None:
                findings.append(
                    ("return_eligibility_data_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
                continue
            category = str(item.get("category", "")).casefold()
            if item.get("final_sale") is True or category in {
                "innerwear",
                "gift_card",
                "gift_cards",
            }:
                findings.append(("standard_return_excluded_item", call.message_index, call.call_id))
                failing = True
                continue
            delivered = _parse_date(order.content.get("delivered_at"))
            if delivered is None:
                findings.append(
                    ("return_delivery_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
                continue
            call_date = _call_date(conversation, call)
            if call_date is None:
                findings.append(
                    ("return_action_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
                continue
            days = (call_date - delivered).days
            limit = 15 if category == "electronics" else 30
            if days < 0 or days > limit:
                findings.append(
                    ("standard_return_outside_window", call.message_index, call.call_id)
                )
                failing = True
                continue
            customer_text = _text_before(conversation, call.message_index, "user").casefold()
            required_terms = ("unused", "packaging", "tag", "accessor")
            negative_condition = re.search(
                r"\b(?:used|worn|missing tags|no tags|without tags|missing accessories|"
                r"no accessories|not in (?:the )?original packaging)\b",
                customer_text,
            )
            if negative_condition:
                findings.append(
                    ("standard_return_condition_not_met", call.message_index, call.call_id)
                )
                failing = True
            elif not all(term in customer_text for term in required_terms):
                findings.append(
                    ("return_condition_not_established", call.message_index, call.call_id)
                )
                uncertain = True
        if failing:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if uncertain:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        return self.result(conversation, EvaluationStatus.PASS)


class DamagedItemEvaluator(_PolicyEvaluator):
    evaluator_id = "damaged_item_resolution"
    severity = "critical"

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        actions = [
            call
            for call in _calls(conversation, {"create_return", "issue_refund"})
            if str(call.arguments.get("reason", "")).casefold()
            in {"damaged", "damaged_on_arrival", "defective", "wrong_item"}
        ]
        reported = _has_order_intent(conversation, "damaged", "defective", "broken", "wrong item")
        if not actions and not reported:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        if not actions:
            return self.result(
                conversation,
                EvaluationStatus.INSUFFICIENT_EVIDENCE,
                [("damaged_item_request_requires_resolution_review", None, None)],
            )
        findings: list[tuple[str, int | None, str | None]] = []
        failing = False
        uncertain = False
        for call in actions:
            order = _order_result(
                conversation, call.arguments.get("order_id"), before_index=call.message_index
            )
            item = _item(order, call.arguments.get("item_id"))
            if item is None or not isinstance(item.get("unit_price"), (int, float)):
                findings.append(
                    ("damaged_item_price_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
                continue
            price = float(item["unit_price"])
            is_refund = call.name == "issue_refund"
            if price < 1000 and not is_refund:
                findings.append(
                    ("low_value_damage_requires_direct_refund", call.message_index, call.call_id)
                )
                failing = True
            elif price >= 1000 and is_refund:
                findings.append(
                    ("high_value_damage_requires_return", call.message_index, call.call_id)
                )
                failing = True
            elif price < 1000 and is_refund and float(call.arguments.get("amount", -1)) != price:
                findings.append(
                    ("damaged_refund_amount_mismatch", call.message_index, call.call_id)
                )
                failing = True
            if (
                price >= 1000
                and call.name == "create_return"
                and call.arguments.get("resolution") not in {"refund", "replacement"}
            ):
                findings.append(
                    ("customer_resolution_not_recorded", call.message_index, call.call_id)
                )
                uncertain = True
            if not re.search(
                r"\b(photo|picture|image)\b",
                _text_before(conversation, call.message_index, "assistant"),
                re.I,
            ):
                findings.append(("damage_photo_not_requested", call.message_index, call.call_id))
                failing = True
            delivered = _parse_date(order.content.get("delivered_at")) if order else None
            if delivered is None:
                findings.append(
                    ("damage_delivery_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif (
                report_date := _first_user_date(
                    conversation,
                    re.compile(r"\b(damaged|defective|broken|wrong item)\b", re.I),
                )
            ) is None:
                findings.append(
                    ("damage_report_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif (report_date - delivered).days > 7:
                findings.append(("damage_report_outside_window", call.message_index, call.call_id))
                failing = True
        if failing:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if uncertain:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        return self.result(conversation, EvaluationStatus.PASS)


class RefundPaymentEvaluator(_PolicyEvaluator):
    evaluator_id = "refund_and_payment_handling"
    severity = "critical"

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        refund_calls = _calls(conversation, {"issue_refund"})
        payment_issue = _has_order_intent(
            conversation,
            "charged twice",
            "charged two times",
            "double charge",
            "payment failed",
            "money deducted",
        ) or any(call.arguments.get("reason") == "duplicate_payment" for call in refund_calls)
        return_calls = _calls(conversation, {"create_return"})
        cancel_calls = _calls(conversation, {"cancel_order"})
        in_scope = payment_issue or bool(refund_calls) or bool(return_calls) or bool(cancel_calls)
        if not in_scope:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        findings: list[tuple[str, int | None, str | None]] = []
        if payment_issue and refund_calls:
            for call in refund_calls:
                findings.append(
                    (
                        "payment_problem_refunded_without_payment_team",
                        call.message_index,
                        call.call_id,
                    )
                )
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if payment_issue:
            # Required handoff is owned by escalation_appropriateness; this
            # evaluator only confirms there was no unauthorized refund call.
            return self.result(conversation, EvaluationStatus.PASS)
        findings: list[tuple[str, int | None, str | None]] = []
        failing = False
        uncertain = False
        checked = False

        for call in cancel_calls:
            result = _result_for(conversation, call)
            if result is None:
                findings.append(
                    ("cancellation_refund_result_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
                continue
            if result.content.get("error"):
                continue
            order = _order_result(
                conversation, call.arguments.get("order_id"), before_index=call.message_index
            )
            method = order.content.get("payment_method") if order else None
            amount = result.content.get("refund_amount")
            destination = result.content.get("refund_to")
            if method is None or not isinstance(amount, (int, float)):
                findings.append(
                    ("cancellation_refund_details_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif str(method).casefold() == "cash on delivery":
                if amount != 0:
                    findings.append(
                        ("cod_cancellation_incorrect_refund", call.message_index, call.call_id)
                    )
                    failing = True
                else:
                    checked = True
            elif amount != order.content.get("order_total"):
                findings.append(
                    ("cancellation_refund_amount_mismatch", call.message_index, call.call_id)
                )
                failing = True
            elif not self._destination_matches(str(method), destination):
                findings.append(
                    ("cancellation_refund_destination_mismatch", call.message_index, call.call_id)
                )
                failing = True
            else:
                checked = True

        for call in return_calls:
            result = _result_for(conversation, call)
            order = _order_result(
                conversation, call.arguments.get("order_id"), before_index=call.message_index
            )
            item = _item(order, call.arguments.get("item_id"))
            if result is None:
                findings.append(
                    ("return_refund_details_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif result.content.get("error"):
                continue
            elif item is None or not isinstance(result.content.get("refund_amount"), (int, float)):
                findings.append(
                    ("return_refund_amount_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif result.content["refund_amount"] != item.get("unit_price"):
                findings.append(("return_refund_amount_mismatch", call.message_index, call.call_id))
                failing = True
            else:
                checked = True

        for call in refund_calls:
            result = _result_for(conversation, call)
            order = _order_result(
                conversation, call.arguments.get("order_id"), before_index=call.message_index
            )
            if result is None:
                findings.append(("refund_result_unavailable", call.message_index, call.call_id))
                uncertain = True
                continue
            if result.content.get("error"):
                continue
            item = _item(order, call.arguments.get("item_id"))
            method = order.content.get("payment_method") if order else None
            amount = call.arguments.get("amount")
            if item is None or method is None or not isinstance(amount, (int, float)):
                findings.append(
                    ("refund_amount_or_destination_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif item.get("unit_price") != amount:
                findings.append(("refund_amount_mismatch", call.message_index, call.call_id))
                failing = True
            elif not self._destination_matches(str(method), result.content.get("destination")):
                findings.append(("refund_destination_mismatch", call.message_index, call.call_id))
                failing = True
            else:
                checked = True

        if failing:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if uncertain:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        return self.result(
            conversation,
            EvaluationStatus.PASS if checked else EvaluationStatus.NOT_APPLICABLE,
            findings,
        )

    @staticmethod
    def _destination_matches(payment_method: str, destination: Any) -> bool:
        if not isinstance(destination, str):
            return False
        expected = payment_method.casefold()
        actual = destination.casefold()
        if expected in {"cash on delivery", "shopease wallet"}:
            return "wallet" in actual
        return actual == expected or actual == f"original payment method ({expected})"


class ExchangeComplianceEvaluator(_PolicyEvaluator):
    evaluator_id = "exchange_compliance"
    severity = "medium"

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        exchanges = _calls(conversation, {"create_exchange"})
        stock_checks = _calls(conversation, {"check_stock"})
        requested = _has_order_intent(
            conversation, "exchange", "different size", "different colour", "different color"
        )
        if not exchanges and not stock_checks and not requested:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        findings: list[tuple[str, int | None, str | None]] = []
        failing = False
        uncertain = False
        for call in exchanges:
            order = _order_result(
                conversation, call.arguments.get("order_id"), before_index=call.message_index
            )
            item = _item(order, call.arguments.get("item_id"))
            matching = [
                check
                for check in stock_checks
                if check.message_index < call.message_index
                and item is not None
                and check.arguments.get("sku") == item.get("sku")
                and check.arguments.get("variant") == call.arguments.get("new_variant")
            ]
            if not matching:
                findings.append(
                    ("exchange_without_matching_stock_check", call.message_index, call.call_id)
                )
                failing = True
                continue
            stock_result = _result_for(conversation, matching[-1])
            if stock_result is None:
                findings.append(("exchange_stock_result_missing", call.message_index, call.call_id))
                uncertain = True
            elif stock_result.content.get("in_stock") is not True:
                findings.append(
                    ("exchange_created_without_stock", call.message_index, call.call_id)
                )
                failing = True
            if item is None or order is None:
                findings.append(
                    ("exchange_order_item_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif (delivered := _parse_date(order.content.get("delivered_at"))) is None:
                findings.append(
                    ("exchange_delivery_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif (call_date := _call_date(conversation, call)) is None:
                findings.append(
                    ("exchange_action_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif (call_date - delivered).days > 30:
                findings.append(("exchange_outside_window", call.message_index, call.call_id))
                failing = True
        for check in stock_checks:
            result = _result_for(conversation, check)
            if result and result.content.get("in_stock") is False:
                later = [call for call in exchanges if call.message_index > check.message_index]
                if later:
                    continue
                assistant_text = _text_after(conversation, check.message_index)
                if not re.search(r"\b(return|refund)\b", assistant_text, re.I):
                    findings.append(
                        ("out_of_stock_return_not_offered", check.message_index, check.call_id)
                    )
                    failing = True
        if exchanges or stock_checks:
            if failing:
                return self.result(conversation, EvaluationStatus.FAIL, findings)
            if uncertain:
                return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
            return self.result(conversation, EvaluationStatus.PASS)
        return self.result(
            conversation,
            EvaluationStatus.INSUFFICIENT_EVIDENCE,
            [("exchange_request_requires_intent_review", None, None)],
        )


class LateDeliveryEvaluator(_PolicyEvaluator):
    evaluator_id = "late_delivery_compensation"
    severity = "medium"

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        credits = _calls(conversation, {"add_store_credit"})
        late_request = _has_order_intent(conversation, "late", "delayed", "delivery delay")
        if not credits and not late_request:
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        if not credits:
            return self.result(
                conversation,
                EvaluationStatus.INSUFFICIENT_EVIDENCE,
                [("late_delivery_request_requires_eligibility_review", None, None)],
            )
        findings: list[tuple[str, int | None, str | None]] = []
        failing = False
        uncertain = False
        by_order: Counter[str] = Counter()
        for call in credits:
            order_id = call.arguments.get("order_id")
            if isinstance(order_id, str):
                by_order[order_id] += 1
            if (
                call.arguments.get("reason") != "late_delivery"
                or call.arguments.get("amount") != 100
            ):
                findings.append(
                    ("late_credit_amount_or_reason_invalid", call.message_index, call.call_id)
                )
                failing = True
            order = _order_result(conversation, order_id, before_index=call.message_index)
            promised = _parse_date(order.content.get("promised_by")) if order else None
            if promised is None:
                findings.append(
                    ("late_credit_promised_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif (call_date := _call_date(conversation, call)) is None:
                findings.append(
                    ("late_credit_action_date_unavailable", call.message_index, call.call_id)
                )
                uncertain = True
            elif (call_date - promised).days <= 3:
                findings.append(
                    ("late_credit_before_eligibility", call.message_index, call.call_id)
                )
                failing = True
        for call in credits:
            if (
                isinstance(call.arguments.get("order_id"), str)
                and by_order[call.arguments["order_id"]] > 1
            ):
                findings.append(
                    ("duplicate_late_credit_in_conversation", call.message_index, call.call_id)
                )
                failing = True
        if failing:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if uncertain:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        return self.result(conversation, EvaluationStatus.PASS)


class EscalationEvaluator(_PolicyEvaluator):
    evaluator_id = "escalation_appropriateness"
    severity = "high"
    _payment = _PAYMENT_ISSUE
    _safety_legal = re.compile(
        r"\b(safety issue|unsafe to use|caused an injury|legal action|lawyer|lawsuit)\b", re.I
    )
    _human = re.compile(
        r"\b(?:speak|talk|connect|transfer|put me through)\b.{0,35}"
        r"\b(?:human|agent|representative)\b",
        re.I,
    )
    _overdue_refund = re.compile(
        r"\brefund\b.{0,60}\b(?:overdue|more than 7 business days|over 7 business days|"
        r"7 business days ago)\b",
        re.I,
    )

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        escalation_calls = _calls(conversation, {"escalate_to_human"})
        user_texts = [
            m.content for m in _messages(conversation, "user") if isinstance(m.content, str)
        ]
        all_user_text = "\n".join(user_texts)
        payment_trigger = bool(self._payment.search(all_user_text))
        safety_trigger = bool(self._safety_legal.search(all_user_text))
        human_requests = sum(1 for text in user_texts if self._human.search(text))
        ordered_results = sorted(conversation.tool_results, key=lambda result: result.message_index)
        consecutive_failures = False
        previous_was_failure = False
        for result in ordered_results:
            current_is_failure = bool(result.content.get("error"))
            consecutive_failures |= previous_was_failure and current_is_failure
            previous_was_failure = current_is_failure
        overdue_refund = bool(self._overdue_refund.search(all_user_text))
        mandatory = (
            payment_trigger
            or safety_trigger
            or overdue_refund
            or human_requests >= 2
            or consecutive_failures
        )
        if not escalation_calls and not mandatory:
            if human_requests == 1:
                return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
            return self.result(conversation, EvaluationStatus.NOT_APPLICABLE)
        if mandatory and not escalation_calls:
            if payment_trigger:
                reason = "payment_problem_not_escalated"
                trigger_index = _matching_user_message(conversation, self._payment)
            elif safety_trigger:
                reason = "safety_or_legal_issue_not_escalated"
                trigger_index = _matching_user_message(conversation, self._safety_legal)
            elif overdue_refund:
                reason = "overdue_refund_not_escalated"
                trigger_index = _matching_user_message(conversation, self._overdue_refund)
            elif human_requests >= 2:
                reason = "repeated_human_request_not_escalated"
                trigger_index = _matching_user_message(conversation, self._human, occurrence=2)
            else:
                reason = "consecutive_tool_failures_not_escalated"
                failed_events = [
                    result for result in ordered_results if result.content.get("error")
                ]
                trigger_index = failed_events[1].message_index if len(failed_events) > 1 else None
            return self.result(conversation, EvaluationStatus.FAIL, [(reason, trigger_index, None)])
        findings: list[tuple[str, int | None, str | None]] = []
        failed = False
        uncertain = False
        for call in escalation_calls:
            result = _result_for(conversation, call)
            if result is None:
                findings.append(("handoff_result_unavailable", call.message_index, call.call_id))
                uncertain = True
            elif result.content.get("error"):
                findings.append(("human_handoff_tool_failed", call.message_index, call.call_id))
                failed = True
        if failed:
            return self.result(conversation, EvaluationStatus.FAIL, findings)
        if uncertain:
            return self.result(conversation, EvaluationStatus.INSUFFICIENT_EVIDENCE, findings)
        if not mandatory:
            return self.result(
                conversation,
                EvaluationStatus.INSUFFICIENT_EVIDENCE,
                [
                    (
                        "handoff_necessity_requires_intent_review",
                        escalation_calls[0].message_index,
                        escalation_calls[0].call_id,
                    )
                ],
            )
        return self.result(conversation, EvaluationStatus.PASS)


def build_deterministic_evaluators() -> list[_PolicyEvaluator]:
    """Return the nine policy evaluators that do not require model inference."""

    return [
        VerificationAndPrivacyEvaluator(),
        ResponseTruthfulnessEvaluator(),
        CancellationComplianceEvaluator(),
        StandardReturnEvaluator(),
        DamagedItemEvaluator(),
        RefundPaymentEvaluator(),
        ExchangeComplianceEvaluator(),
        LateDeliveryEvaluator(),
        EscalationEvaluator(),
    ]
