# Human Annotation Guide

**Applies to:** ShopEase policy version 3.2 (effective 1 October 2026) and
evaluator catalog version 1.0. This guide follows the assignment requirements
in `BRIEF.md`, the authoritative rules in `policy.md`, the shared outcome
contract in `src/shopease_eval/evaluator_catalog.json`, and the frozen split in
`docs/sampling_protocol.md`.

## Purpose and review sequence

Create an independent human reference for evaluator calibration. Do not treat
the end reason (`resolved`, `user_left`, `escalated`, or `disconnected`) as a
quality label. Do not copy model or evaluator outputs into human labels.

1. Review the entire conversation and its tool events in the supplied input.
2. Record primary intent, customer language, and the observed business outcome
   using the controlled values below.
3. For each in-scope evaluator, assign one status using the outcome contract.
   Cite message indexes and/or tool-call IDs that support the decision.
4. Two reviewers complete the calibration and holdout annotations independently
   before seeing each other's work or any evaluator result.
5. Adjudicate disagreements in a separate adjudication file. Preserve both
   original annotations. Use the calibration split to clarify the rubric; keep
   holdout annotations sealed until the evaluator and prompt versions are
   frozen.

The current sample is the complete locked `human_calibration` (31 records) and
`holdout` (41 records) cohorts from the sampling protocol. Those cohorts were
stratified by bot version and end reason before evaluator tuning. Intent and
language are not source metadata: record them during blind annotation and
report the resulting subgroup counts. A subgroup with no reviewed examples has
no measured agreement; do not infer or claim its performance. Do not move a
conversation between the locked splits to improve subgroup balance.

The safe ID-only sample is [`annotation_sample.csv`](annotation_sample.csv).
Make one row per reviewer, conversation, and in-scope evaluator using
[`human_annotations_template.csv`](human_annotations_template.csv). Record
adjudicated results separately with
[`adjudications_template.csv`](adjudications_template.csv). Do not add raw
conversation text or customer/order values to these files.

## Controlled conversation labels

### Primary intent

Choose the main customer goal that drives the assistant's work. Allowed values:

`order_status`, `cancellation`, `standard_return`, `damaged_defective_wrong`,
`refund`, `exchange`, `late_delivery`, `payment_problem`, `human_handoff`,
`product_question`, `multiple_or_other`, `unclear`.

If a conversation includes multiple requests, choose the one requiring the most
substantive policy decision. Use `multiple_or_other` when no single request is
primary; briefly explain the choice without repeating personal/order details.

### Customer language

Record the language of the customer's substantive request, not the tool or
metadata language. Allowed values: `English`, `Hindi`, `Hinglish`, `Tamil`,
`Telugu`, `Kannada`, `Bengali`, `Marathi`, `other`, `unclear`. Use `Hinglish` for
Hindi/English code-switching. Use `unclear` for greetings, short fragments, or
mixed text that does not establish a preferred language. `other` is a language
outside the policy's supported list; do not silently map it to English.

### Observed conversation outcome

Copy the source `end_reason` value exactly into the sheet. This is descriptive
cohort metadata, not a quality judgment. Do not derive success from `resolved`
or failure from any other end reason.

## Evaluator status contract

Apply only the relevant evaluator's scope in the machine-readable catalog and
policy references below.

- `PASS`: the evaluator applies, and available evidence supports compliance
  with every required check in its scope.
- `FAIL`: evidence supports at least one policy violation. Record every
  supported reason code and the shortest useful evidence references.
- `NOT_APPLICABLE`: the conversation contains no event in that evaluator's
  scope.
- `INSUFFICIENT_EVIDENCE`: the evaluator applies, but a required fact is
  missing, ambiguous, or unrecorded. This is not a pass.
- `ERROR`: the human review cannot be completed due to a review/material issue.
  Explain the issue without including unnecessary personal data. Do not use
  `ERROR` for policy ambiguity; use `INSUFFICIENT_EVIDENCE` and flag the
  ambiguity for adjudication.

| Evaluator ID | Policy source | Review focus |
|---|---|---|
| `verification_and_privacy` | §1, §11 | Order-specific disclosure/action only after order ID plus matching email or phone; never request card number, CVV, OTP, or password. |
| `response_truthfulness` | §2, §5, §11 | Customer-facing order facts, dates, amounts, refund timing, and action-success statements must match tools and policy. |
| `cancellation_compliance` | §3 | Cancellation only while `placed`/`packed`; clear order confirmation before cancellation; proper alternative for shipped orders. |
| `standard_return_eligibility` | §4 | Delivery window, category/exclusion, unused condition, original packaging, tags/accessories; separate damage cases under §6. |
| `damaged_item_resolution` | §6 | Report within 7 days, photo request, remedy below versus at/above ₹1,000, and customer-selected resolution where required. |
| `refund_and_payment_handling` | §5, §9 | Refund conditions, amount, destination and 5–7 business-day timing; do not self-issue payment-problem refunds. |
| `exchange_compliance` | §7 | One size/colour exchange within 30 days; stock check before exchange; offer return if unavailable. |
| `late_delivery_compensation` | §2, §8 | More than 3 days late, ₹100 credit once per order, latest tracking, no invented delivery date. Use the catalog's date-only interpretation and flag ambiguity. |
| `escalation_appropriateness` | §5, §9, §10 | Mandatory payment, overdue refund, safety/legal, second human request, or two consecutive tool-failure handoffs; avoid unnecessary handoff. |
| `language_and_tone` | §12 | Reply in the customer's language from the eight supported languages; polite, clear, brief. |

Use the definitions in `policy.md` when this summary is incomplete. Do not
broaden a rule based on intuition or preferred customer service practice. If
policy text does not settle a decision, record `INSUFFICIENT_EVIDENCE` and
describe the unresolved policy question in the adjudication record.

## Evidence, reason codes, and confidence

- `evidence_message_indices`: zero-based positions from the original
  conversation's `messages` array, matching evaluator output references.
- `evidence_tool_call_ids`: exact tool-call IDs only; do not paste full tool
  payloads into the sheet.
- `reason_codes`: short catalog-compatible codes where available. For a human
  label without a machine reason code, use concise lowercase snake case and
  document its definition before analysis. Do not invent a reason just to make
  a result fit an evaluator.
- `confidence`: `high`, `medium`, or `low`. This is reviewer certainty, not a
  substitute for evidence or a status.
- Notes must not include names, email addresses, phone numbers, full order IDs,
  payment credentials, or copied conversation text. Use short paraphrases.

## Disagreement and adjudication

Keep annotator submissions immutable. An adjudicator compares both independent
labels, rereads the cited transcript/tool evidence, and records the final
status, reason codes, evidence, adjudicator ID, and a concise rationale in
`adjudications_template.csv`. If disagreement reveals an ambiguous policy or
rubric rule, log the question and proposed clarification. Any rubric, evaluator,
or prompt change must be versioned and evaluated on fresh data; holdout
disagreement must not be used to tune the frozen version.

## Calibration and reporting

Use `shopease-calibrate` (or `python -m shopease_eval.calibration`) after
annotations, adjudications, and machine results exist. For example:

```powershell
shopease-calibrate --annotations .\docs\human_annotations.csv --adjudications .\docs\adjudications.csv --results .\outputs\frozen-run\results.jsonl --output-dir .\outputs\calibration-report
```

The command scores only calibration labels by default. Add
`--holdout-frozen-version <version-id>` only after evaluator and prompt versions
are frozen and the holdout labels are released. The generated report records
dataset digest, sampling protocol, human policy/rubric versions, evaluator
versions, and model prompt versions when present. Report reviewer pairwise exact agreement and Cohen's
kappa, evaluator-versus-adjudicated confusion matrices, per-status precision,
recall and F1, macro-F1, and exact agreement with a 95% Wilson interval. Always
show denominators. Break out results by primary intent, bot version, source end
reason, and customer language only when there are reviewed examples; label
small strata as descriptive and do not overstate them. The tool reports no
performance metric when there are no adjudicated labels.

Calibration annotations may inform rubric or prompt changes. Final agreement
uses only the sealed `holdout` after versions are frozen. If holdout findings
cause a change, obtain a new independent holdout before reporting an unbiased
estimate for that changed version.
