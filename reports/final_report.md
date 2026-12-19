# ShopEase Chatbot Evaluation — Final Report

**Run date:** 19 December 2026 · **Policy:** ShopEase v3.2 · **Dataset:** 200 synthetic conversations, SHA-256 `228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad`

## Evaluators and findings

The offline system runs nine deterministic policy evaluators (v0.1) and a separate trace-integrity diagnostic (v1.0). On all 200 conversations it produced 2,000 evaluator rows with zero evaluator errors. Trace integrity passed 185, marked 12 not applicable, and found three incomplete traces.

The policy evaluators flagged 33 failure rows across 32 distinct conversations. The largest recurring candidate signals were order details disclosed before verification (8 conversations), ineligible standard returns created (6), exchange flow/stock handling issues (5), damaged-item remedy issues (4), and late-delivery credit issues (4). These counts are evidence-linked review candidates, not calibrated rates or confirmed causal root causes. Full denominators and examples are in [`step7_policy_evaluation.md`](step7_policy_evaluation.md).

## Model comparison

On the same 40 locked holdout conversations, Groq `openai/gpt-oss-20b` returned 10 schema-valid judgments and 30 rate-limit errors. OpenRouter `nvidia/nemotron-3.5-lightning:free` returned 40 outputs rejected by strict schema validation. There are no paired valid judgments and no human labels; accuracy, agreement, precision/recall, and production suitability cannot be measured. **No model is selected.** See [`step8_model_comparison.md`](step8_model_comparison.md).

## Calibration, maintenance, and submission status

The human annotation guide, frozen calibration/holdout split, templates, calibration CLI, and operating runbook are implemented. Independent labels and adjudication are still needed. Evaluate rule and prompt changes on calibration data, freeze versions, then use untouched holdout labels for final metrics. Maintain the project with the documented Python, pytest, Ruff, versioned policy catalog, and no-network deterministic workflow in [`../docs/operations.md`](../docs/operations.md).

The complete AI chat exports required by the assignment are **not included**; they must be exported authentically from the chat application. This file and the supporting analysis are not substitutes for those exports. Until human labels and chat exports are added, this is a reproducible preliminary submission package, not a fully validated final submission.
