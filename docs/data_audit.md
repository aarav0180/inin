# Conversation Data Audit

## Scope and method

This audit describes the supplied `conversations.jsonl` as it was received. It checks JSONL parsing, record structure, message/tool shapes, timestamps, and tool-call/result linkage. It reports aggregates and conversation IDs for incomplete event traces; it does not reproduce names, email addresses, phone numbers, order IDs, or message text.

The dataset is synthetic per the assignment brief. Its byte-level SHA-256 fingerprint is:

```text
228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad
```

## Dataset summary

| Check | Result |
|---|---:|
| Non-empty JSONL records | 200 / 200 |
| Invalid JSON records | 0 / 200 |
| Unique conversation IDs | 200 / 200 |
| Top-level required fields present and non-null | 7 / 7 fields in every record |
| Role-specific required message fields/types valid | 1,921 / 1,921 messages |
| Tool-call objects have ID, known name, and object arguments | 303 / 303 calls |
| Duplicate tool-call IDs within a conversation | 0 / 200 conversations |
| Message timestamp parse failures | 0 / 1,921 |
| Conversations with out-of-order message timestamps | 0 / 200 |
| Conversation message count | 3–14 |
| Conversation time range | 1–28 November 2026 (all timestamps UTC+05:30) |

Every record has the same top-level fields: `conversation_id`, `channel`, `bot_version`, `started_at`, `ended_at`, `end_reason`, and `messages`. All 200 records use `web_chat`. IDs are unique and range from `conv_0001` through `conv_0200`.

## Cohort counts

| Bot version | Resolved | User left | Escalated | Disconnected | Total |
|---|---:|---:|---:|---:|---:|
| `2026.10.4` | 90 | 13 | 8 | 5 | 116 |
| `2026.11.1` | 62 | 13 | 7 | 2 | 84 |
| **Total** | **152** | **26** | **15** | **7** | **200** |

These are observed end reasons, not quality labels. Do not treat `resolved` as proof of a good answer or `user_left` as proof of a failure.

## Message and tool shapes

There are 1,921 messages: 653 user, 968 assistant, and 300 tool messages.

- User messages have string `content` and `ts`; 12 messages also have an `attachments` array. Attachment objects contain `type` and `name` fields.
- Assistant messages have string `content`, except for 303 tool-call messages whose `content` is null and which contain `tool_calls`.
- Tool messages have a `tool_call_id`, `name`, structured `content`, integer `latency_ms`, and `ts`.
- Tool result payloads vary by success/error and optional arguments. Evaluators must inspect the actual result shape rather than assume every result contains success fields.

| Tool | Calls | Results | Observed result errors |
|---|---:|---:|---|
| `get_order` | 185 | 182 | 10 `TIMEOUT`; 3 `NOT_FOUND` |
| `create_return` | 34 | 34 | 0 |
| `cancel_order` | 22 | 22 | 2 `ORDER_ALREADY_SHIPPED` |
| `escalate_to_human` | 15 | 15 | 0 |
| `add_store_credit` | 13 | 13 | 0 |
| `check_stock` | 13 | 13 | 0 |
| `create_exchange` | 12 | 12 | 4 `OUT_OF_STOCK` |
| `issue_refund` | 9 | 9 | 0 |
| **Total** | **303** | **300** | **19** |

The 19 error results are tool responses, not automatically chatbot policy failures. Evaluation should assess whether the assistant handled the returned error correctly.

Three `get_order` calls have no corresponding tool result, and those conversation logs end immediately after the call: `conv_0051`, `conv_0090`, and `conv_0175`. These cases do not provide evidence about what the tool returned or how the assistant handled it. Relevant evaluators should mark them insufficient evidence (or an explicit trace-completeness issue), not pass them by default.

## Data-quality implications for evaluator design

1. Join tool calls and results by `tool_calls[].id` and `tool_call_id`; do not infer success from an assistant claim alone.
2. Treat tool errors and missing tool results as distinct states. A tool error may still be handled correctly, while a missing result limits what can be concluded.
3. Use timestamps and tool payloads for time-dependent policy checks. Parse timezone offsets instead of assuming local or UTC time.
4. Keep evidence minimal. Prefer conversation ID, message index, tool name, and a short reason code over copying customer or order fields into results.
5. The data has only two bot versions and small `disconnected`/`escalated` subgroups. Report denominators and avoid strong subgroup claims from tiny samples.
6. Language and user intent are not explicit top-level labels. Any language/intent cohort must be derived and reviewed; do not describe the dataset as pre-stratified on either dimension.

## Audit limitations

This is a structural audit, not a human quality review. The schema and counts are verified for the supplied file fingerprint only. New input files may contain new fields, tools, result shapes, languages, or malformed records and must be audited by the eventual loader before evaluation.
