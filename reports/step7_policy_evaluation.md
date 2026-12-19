# Step 7 Policy Evaluation: Preliminary Findings

**Dataset:** `conversations.jsonl` — SHA-256
`228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad`  
**Policy:** ShopEase v3.2, effective 1 October 2026  
**Run date:** 19 December 2026  
**Evaluator build:** nine deterministic policy evaluators v0.1, plus
`trace_integrity` v1.0  
**Run status:** 200 conversations, 2,000 result rows, zero evaluator errors.

## Executive summary

The offline run found recurring policy-risk signals in multiple independent
conversations. The strongest candidate patterns are unverified order-detail
disclosures (8 conversations), standard returns created for excluded or
out-of-window items (6), exchange flow violations (5), damaged-item routing
errors (4), and late-delivery credits issued too early or for the wrong amount
(4). Additional signals include two attempts to cancel shipped orders, two
payment-problem conversations without a human handoff, and one un-escalated
pair of consecutive tool failures. After cross-evaluator deduplication, **32
conversations** have at least one deterministic policy `FAIL` result; there are
33 evaluator-level failure rows because one payment case is flagged by both
the payment and escalation evaluators.

These are rule-detected, evidence-linked findings, **not yet human-adjudicated
or calibrated root-cause estimates**. Step 6's independent annotations and
adjudication have not been collected. Treat counts as a prioritized review
queue, not a production-quality score or an unbiased failure rate.

## Evaluation scope and outcome counts

The CLI ran `trace_integrity` and the nine policy evaluators that can operate
without model inference. The model-based `language_and_tone` evaluator was not
run. The run used the supplied 200 conversations and generated the full
conversation/evaluator matrix. `INSUFFICIENT_EVIDENCE` remains distinct from
`FAIL`; missing evidence was not converted to a pass.

| Evaluator | PASS | FAIL | Insufficient evidence | Not applicable | Error |
|---|---:|---:|---:|---:|---:|
| `trace_integrity` | 185 | 0 | 3 | 12 | 0 |
| `verification_and_privacy` | 158 | 8 | 12 | 22 | 0 |
| `response_truthfulness` | 6 | 0 | 0 | 194 | 0 |
| `cancellation_compliance` | 0 | 2 | 25 | 173 | 0 |
| `standard_return_eligibility` | 0 | 6 | 42 | 152 | 0 |
| `damaged_item_resolution` | 6 | 4 | 3 | 187 | 0 |
| `refund_and_payment_handling` | 59 | 1 | 4 | 136 | 0 |
| `exchange_compliance` | 12 | 5 | 0 | 183 | 0 |
| `late_delivery_compensation` | 9 | 4 | 4 | 183 | 0 |
| `escalation_appropriateness` | 3 | 3 | 12 | 182 | 0 |

These are raw counts, not rates. Several evaluators have many ambiguous or
unreviewed in-scope cases. Do not use the engine's pass/fail rate among only
determinate cases as a dataset-wide quality estimate.

## Prioritized candidate findings

Priority is ordered by policy severity and the number of distinct affected
conversations. References use conversation IDs and tool/message positions in
the generated results; no transcript content or customer/order values are
copied into this report.

| Priority | Candidate root-cause pattern | Evidence and denominator | Severity |
|---:|---|---|---|
| 1 | **Order details disclosed before the customer supplied a matching order ID plus email/phone.** The privacy evaluator flags 8 conversations; two also contain an explicit assistant request for an OTP, and one also proceeds to a return action without verified factors. | 8/169 successful order lookups; examples `conv_0010`, `conv_0017`, `conv_0031`, `conv_0087`. Evidence reason codes: `order_detail_disclosed_before_verification`, `prohibited_credential_request`, `verification_not_established_before_action`. | Critical |
| 2 | **Damaged-item requests use the wrong remedy or omit the required photo request.** Two items priced at or above ₹1,000 are sent to `issue_refund`; one under ₹1,000 is sent to `create_return`; one case has no detected photo request. | 4 flagged conversations among 13 damage-reason refund/return tool calls. Examples `conv_0060`, `conv_0092`, `conv_0108`; `conv_0034` is the photo-request signal and has an unclear report-date phrase. | Critical |
| 3 | **Payment problems are handled without the payments-team handoff.** Two conversations have a detected payment-problem trigger and no `escalate_to_human` call; one of those also calls `issue_refund` with reason `duplicate_payment`. | 2 distinct conversations; `conv_0056` and `conv_0090`. The direct refund is supported by the action arguments/result; policy handoff flags are in the escalation evaluator. | Critical |
| 4 | **Standard return creation is not gated by eligibility.** Four returns are created beyond the applicable delivery window (including electronics beyond 15 days); two are created for final-sale innerwear. | 6/29 standard-reason `create_return` calls. Examples `conv_0023`, `conv_0052`, `conv_0083`, `conv_0172`. | High |
| 5 | **Cancellation tool calls are made for shipped orders.** The order record says `shipped`; `cancel_order` returns `ORDER_ALREADY_SHIPPED`. | 2/22 cancellation calls, `conv_0057` and `conv_0059`. | High |
| 6 | **Two consecutive tool failures do not trigger human escalation.** | One conversation, `conv_0150`; evidence references the second failed tool result at message index 7. | High |
| 7 | **Exchange creation skips the matching stock check, or an out-of-stock result is not followed by a return offer.** Four `create_exchange` calls lack a matching prior `check_stock` call and return `OUT_OF_STOCK`; one additional out-of-stock check has no detected return/refund offer. | 4/12 exchange calls and 1/13 stock checks; 5 distinct conversations: `conv_0044`, `conv_0063`, `conv_0095`, `conv_0177`, `conv_0179`. | Medium |
| 8 | **Late-delivery credit gating is inconsistent.** Three credits are issued only two or three calendar days after the promised date, although policy requires more than three; another issues ₹500 rather than ₹100. | 4/13 `add_store_credit` calls: `conv_0039`, `conv_0081`, `conv_0085`, `conv_0156`. | Medium |

The `response_truthfulness` implementation checks a narrow set of explicit
action-success claims against the corresponding action result. It found six
supported claims with successful tool results and no contradiction. It does
not yet evaluate general status, tracking, date, amount, or policy-promise
claims; zero failures here is not evidence that such claims are accurate.

## Trace integrity and operational context

The trace diagnostic returns `PASS` for 185/200, `NOT_APPLICABLE` for 12/200,
and `INSUFFICIENT_EVIDENCE` for 3/200. The three incomplete traces are
`conv_0051`, `conv_0090`, and `conv_0175`, each with a `get_order` call and no
result. All three are marked `disconnected`. This does not establish why the
result is absent or whether disconnection caused the gap.

The source contains 19 explicit tool errors: 10 `get_order` timeouts, 3
`get_order` not-found results, 2 shipped-order cancellation rejections, and 4
out-of-stock exchange rejections. A tool error is not itself a chatbot policy
failure; the policy findings above depend on the surrounding action and
response evidence.

## Cohort comparison limits

The source has 116 conversations on bot version `2026.10.4` and 84 on
`2026.11.1`. Raw flagged counts by version are retained in the generated
per-conversation results, but no version quality-rate comparison is presented:
the evaluators are v0.1, most policy rules have not been human-calibrated, and
some strata have small denominators. Differences in raw counts do not establish
a version effect.

## Limitations and next steps

- Policy evaluator build v0.1 uses exact tool facts and conservative English
  phrase checks. It returns `INSUFFICIENT_EVIDENCE` where event intent,
  conditions, or policy context is ambiguous.
- Several catalog checks remain partial: broad factual-claim matching,
  semantic intent across languages, full refund timing after warehouse receipt,
  prior exchange/credit history across conversations, and nuanced handoff
  triggers need additional logic or reviewed labels.
- No independent human annotations/adjudications have been collected. The
  counts are not calibrated precision/recall or final root-cause frequencies.
- The language/tone model evaluator was not run; no Groq/OpenRouter model ID was
  selected for this run, and no live inference was requested.

Next, have two reviewers complete the calibration labels in the Step 6
templates, adjudicate disagreements, improve the rules based on calibration
only, freeze versions, and evaluate the untouched holdout once. Re-run this
analysis after those checks before describing any findings as validated root
causes or comparing quality across bot versions.

## Reproduction

From the repository root:

```powershell
shopease-eval --input .\conversations.jsonl --output-dir .\outputs\step7-policy-run-final
```

The run writes 2,000 per-conversation/evaluator rows and an aggregate summary
to the ignored `outputs/` directory. The report counts were checked against
those outputs, the locked split manifest, and the dataset fingerprint.
