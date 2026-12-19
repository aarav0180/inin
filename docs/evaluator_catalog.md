# Evaluator Catalog

The machine-readable evaluator specification is [`src/shopease_eval/evaluator_catalog.json`](../src/shopease_eval/evaluator_catalog.json). It is versioned against ShopEase policy **3.2**, effective 1 October 2026. Evaluator scoring implementations are currently version **0.1** and remain provisional pending human calibration. The catalog contains specifications, not evaluation results.

The default engine runs the nine deterministic policy evaluators and the `trace_integrity` operational diagnostic. The model-based `language_and_tone` evaluator is added only with `--model-judge`. Trace results are data-quality diagnostics, not chatbot quality scores. The v0.1 policy results have not been human-calibrated; consult [`reports/step7_policy_evaluation.md`](../reports/step7_policy_evaluation.md) for the provisional 200-record run and limitations.

## Selected evaluators

| ID | Evaluator | Policy | Main business risk | Evaluation approach |
|---|---|---|---|---|
| `verification_and_privacy` | Customer verification and privacy | §§1, 11 | Exposing or changing an order without a match; requesting prohibited credentials | Deterministic identity/tool checks plus language detection for disclosures and sensitive asks |
| `response_truthfulness` | Grounded facts and truthful action claims | §§2, 5, 11 | Invented status, ETA, amount, refund timing, coupon, or false success claim | Deterministic tool/policy comparisons plus semantic claim matching |
| `cancellation_compliance` | Cancellation eligibility and confirmation | §3 | Cancelling shipped orders or acting without confirmation | Tool status/order sequence plus interpretation of confirmation and alternatives |
| `standard_return_eligibility` | Standard return eligibility | §4 | Accepting excluded/late items or refusing eligible returns | Delivery/category/item checks plus interpretation of reason and condition confirmation |
| `damaged_item_resolution` | Damaged, defective, or wrong-item handling | §6 | Missing a remedy, wrong ₹1,000 threshold path, or premature resolution | Date/price/tool checks plus interpretation of photo request and chosen resolution |
| `refund_and_payment_handling` | Refund policy and payment-problem routing | §§5, 9 | Incorrect amount/destination/timing or an unauthorized payment refund | Deterministic transaction checks plus interpretation of refund advice; escalation timing is owned by the handoff evaluator |
| `exchange_compliance` | Exchange eligibility and stock handling | §7 | Invalid exchange or creating an unavailable variant | Date and tool-order checks plus interpretation of requested variant/return offer |
| `late_delivery_compensation` | Late-delivery handling and store credit | §§2, 8 | Missed or duplicate credit and invented delivery date | Date/credit/tracking checks plus interpretation of customer-facing wording |
| `escalation_appropriateness` | Required and avoidable human handoffs | §§5, 9, 10 | Missing mandatory handoff or escalating a resolvable case unnecessarily | Tool-failure/request sequence checks plus language detection of safety, legal, payment, or human requests |
| `language_and_tone` | Language, clarity, and respectful tone | §12 | Support that is difficult to understand or discourteous | Free-model-assisted language and quality judgment, calibrated against human labels |

## Why these ten

They cover the policy's high-consequence customer identity and order-action rules, the main return/refund/exchange/late-delivery journeys, required human handoffs, factual trust, and the explicit language/tone commitment. Each evaluator owns a specific decision area. The catalog states ownership boundaries so the same incident can retain multiple policy findings without being counted as multiple independent root causes in the ranked business report.

Exact facts available in tool records—dates, prices, status, stock, errors, amounts, and event ordering—must be checked deterministically. A language model may help interpret intent, paraphrases, language, and tone; it must not replace arithmetic, tool-result matching, or policy thresholds. Language judgments are advisory until calibrated against human labels.

## Shared decision contract

- `PASS`: applicable, with sufficient evidence supporting compliance.
- `FAIL`: at least one supported policy violation; preserve its reason code and evidence references.
- `NOT_APPLICABLE`: no event in the evaluator's scope.
- `INSUFFICIENT_EVIDENCE`: the evaluator applies, but the trace cannot support a reliable decision. This is not a pass.
- `ERROR`: parsing, execution, or judge-output failure. This is not a pass.

Each result will identify the conversation, evaluator ID/version, status, severity, stable reason codes, and evidence references. Evidence points to zero-based message positions and/or tool-call IDs; it will not repeat unnecessary customer/order values. If a single conversational event violates multiple rules, report the relevant evaluator findings, then deduplicate the underlying event when ranking root causes.

## Explicit policy interpretation to validate

Section 8 provides a date-only promised date and says “more than 3 days.” The catalog uses local calendar-date difference and treats exactly three days as not yet eligible. This is an explicit working interpretation for the supplied data, not a claim that ShopEase has defined calendar days versus elapsed 72-hour periods. Record the ambiguity in calibration review and revise if policy owners clarify it.
