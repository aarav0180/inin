# Implementation Goals

## Project objective

Build a reproducible, maintainable evaluation system for the ShopEase support chatbot. It should assess policy compliance and customer experience, produce evidence-backed findings from the supplied 200 conversations, compare available models, and be runnable on new JSONL conversation data.

## Constraints and working agreements

- Follow `BRIEF.md`, `policy.md`, `rules.md`, and `tools.md` as the project requirements and source of truth.
- Use Python and free local development tools. Groq and OpenRouter are the hosted model providers; use only genuinely free models and quotas. Keep hosted model calls optional and configurable, with deterministic offline checks available.
- Use deterministic checks for facts available in conversation and tool records. Use an LLM judge only where language understanding is needed.
- Do not represent unverified or unmeasured results as findings. Distinguish pass, fail, not applicable, insufficient evidence, and evaluator error.
- Add focused tests in `tests/` as each feature is implemented. Keep fixtures synthetic or minimized.
- Preserve the supplied data. Keep API keys out of source control. Send only the minimum conversation text needed for an optional model judgment. After each completed step, run its focused tests, inspect the changes, then commit and push to the configured GitHub remote as the user has authorized. Exclude credentials, unnecessary generated output, and unrelated files.
- Keep the final report to two pages maximum and include the complete AI chat exports as a separate deliverable.

## Implementation sequence

### 1. Establish the project baseline

**Work**

- Confirm the repository layout and keep assignment inputs at the repository root.
- Add a Python project configuration, dependency specification, `.gitignore`, and a `README.md` skeleton.
- Define how the CLI accepts an input JSONL file and where it writes results.

**Completion checks**

- A clean environment can install the documented free dependencies.
- Generated files, credentials, and temporary outputs are excluded from version control as appropriate.
- The original assignment files remain unchanged.

### 2. Audit and document the input data

**Work**

- Validate JSONL parsing and required fields; identify optional fields, tool event shapes, errors, and malformed records.
- Document the conversation schema and the two observed bot versions.
- Define reproducible sampling and holdout rules before tuning evaluators.

**Completion checks**

- The data audit reports record counts and schema issues with clear denominators.
- Input loading fails clearly on invalid records and never silently drops them.
- No customer/order details are unnecessarily copied into logs or fixtures.

### 3. Specify the evaluator set

**Work**

- Define up to 10 evaluators, each mapped to the relevant ShopEase policy section and business risk.
- For each evaluator, specify applicability, inputs, decision logic, output schema, evidence requirements, and known limitations.
- Cover the highest-risk areas: customer verification, tool-grounded facts, cancellation, returns/refunds, damaged or wrong items, exchanges, late-delivery credit, escalation/payment issues, prohibited requests, and language/tone.
- Keep exact tool and policy checks deterministic where possible; reserve model judgments through Groq or OpenRouter for subjective language quality or ambiguous intent.

**Completion checks**

- Each evaluator has clear pass/fail criteria and a non-pass state for ambiguity or missing evidence.
- No policy rule is silently broadened beyond the text of `policy.md`.
- Evaluators can return concise evidence linked to conversation messages or tool events.

### 4. Build the evaluator engine and tests

**Work**

- Implement JSONL loading, normalization, tool-call/result matching, evaluator interfaces, aggregation, and CLI execution as separate components.
- Return structured results with conversation ID, evaluator ID/version, status, evidence, and error details where applicable.
- Add `tests/` fixtures for compliant, violating, boundary, missing-data, and malformed-input cases for each implemented feature.
- Add regression tests whenever analysis reveals a defect.

**Completion checks**

- Deterministic evaluation works offline and does not mutate source records.
- A new input file can be evaluated without access to the supplied 200 conversations.
- Failures and unsupported cases are visible; they are never converted into passing scores.

### 5. Add optional model-judge adapters — complete

**Work**

- Add opt-in Groq and OpenRouter integrations using `GROQ_API_KEY` and `OPENROUTER_API_KEY` environment variables and configurable provider/model IDs.
- At run time, confirm the selected model is available at no charge under the selected provider's free offering; do not assume a model ID or quota stays available.
- Use a versioned prompt and strict structured output validation. Cache completed judgments and support resumable runs.
- Handle rate limits, unavailable models, malformed outputs, and API failures as explicit errors. Respect free-tier quotas, prohibit paid fallbacks, and avoid paid billing/credit purchases.

**Completion checks**

- The default evaluator run makes no network calls.
- Tests mock the API and verify successful, malformed, rate-limited, and failed responses.
- No secret or unnecessary conversation content is written to logs.

**Implemented**

- Optional Groq and OpenRouter adapters are opt-in and validate model IDs against free-only rules. The default CLI path remains offline.
- Added versioned language/tone judging with strict JSON validation, PII redaction, minimized transcript inputs, and explicit safe error reason codes.
- Added SQLite result-only caching, resumable cache hits, and a persistent local rolling request cap (40 per provider per 24 hours by default; lower caps are configurable).
- Added `.env.example`; provider keys are read from the ignored local `.env`. No live API calls are made by tests.
- Step 5 verification: focused model-judge tests passed (7); complete suite passed (25); Ruff lint and format checks passed; offline CLI processed all 200 records. No live model request was made. Optional SDK installation could not complete because this environment could not reach the package index.

### 6. Establish human calibration and drift monitoring — workflow implemented; human labels pending

**Work**

- Create a human annotation guide with policy-grounded label definitions and examples.
- Select a stratified sample across intent, bot version, outcome, and language for independent human review; keep a separate holdout from any prompt tuning.
- Compare evaluator outcomes with adjudicated human labels using confusion matrices, precision, recall, F1, and agreement statistics where appropriate. Include sample sizes and uncertainty.
- Define review thresholds, periodic audits, change-triggered recalibration, disagreement review, and evaluator versioning.

**Completion checks**

- Calibration results are reported only for judgments actually collected.
- The method explains how disagreement is adjudicated and how evaluator changes are validated on holdout data.
- A drift response identifies who reviews changes, what is paused, and how revised versions are released.

**Implemented in this step**

- Added a policy 3.2 annotation guide covering all ten catalog evaluators, the shared status contract, evidence references, independent review, disagreement adjudication, and holdout leakage controls.
- Added an ID-only annotation sample copied from the frozen split manifest (31 calibration and 41 holdout conversations), plus blank independent-annotation and adjudication templates. The sample matches the locked dataset fingerprint; no customer text or labels are prefilled.
- Added a calibration command that reports reviewer agreement, Cohen's kappa, confusion matrices, per-status precision/recall/F1, macro-F1, exact agreement with Wilson intervals, and descriptive subgroup metrics when labels exist.
- Holdout metrics are excluded unless an explicit frozen evaluator/prompt version is provided. The tool emits no performance metrics for empty label inputs.
- Step 6 verification: 8 focused tests and all 33 project tests passed; Ruff lint and format checks passed. The blank-template CLI run produced an explicit no-human-labels report; no empirical calibration score was reported.
- **Pending:** two independent human reviews and adjudication. No human labels or measured agreement results have been fabricated; intent/language subgroup coverage can only be described after review.

### 7. Evaluate the 200 supplied conversations and verify root causes — preliminary deterministic evaluation complete; validation pending

**Work**

- Run the finalized evaluators and create conversation-level evidence outputs plus aggregate summaries.
- Group failures into actionable root-cause categories, rank them by verified frequency and severity, and include denominators.
- Review representative evidence and check that each proposed root cause recurs across conversations rather than relying on one example.
- Separate confirmed findings from weak signals, evaluator uncertainty, and data limitations.

**Completion checks**

- Every ranked finding has reproducible counts, evidence references, and a clear explanation of how it was verified.
- Rates are compared only across comparable cohorts, including bot versions where relevant.
- Findings do not overstate causality beyond what conversation logs support.

**Preliminary work completed**

- Implemented nine deterministic tool/policy evaluators at version 0.1, retaining `trace_integrity` v1.0. Language/tone remains opt-in via a model judge and was not run.
- Ran the ten offline evaluators across all 200 conversations (2,000 rows; zero evaluator errors) and preserved the final run under ignored `outputs/step7-policy-run-final/`.
- Added [`reports/step7_policy_evaluation.md`](reports/step7_policy_evaluation.md) with raw outcome counts, evidence-linked recurring policy signals, denominators, cohort limits, evaluator scope limitations, and actionable candidate fixes. The report distinguishes candidates from human-validated root causes.
- Added regression tests against the original dataset fingerprint, synthetic policy-boundary cases, and the complete evaluator matrix.
- **Validation pending:** the rules are v0.1 and have not been compared with independent human labels; the language/tone judge was not run. Collect and adjudicate Step 6 labels, improve rules on calibration only, freeze versions, and evaluate holdout before making final root-cause or bot-version quality claims.

### 8. Compare free Groq and OpenRouter models and select a production candidate

**Work**

- Identify individual free models currently available from both providers and record exact model IDs and the quota information shown in each account at evaluation time.
- Run the same prompts and held-out sample against each available candidate, using identical inputs and evaluator versions.
- Compare agreement with human labels, safety-critical error rates, consistency, latency, failure rate, and free-tier feasibility.
- Recommend a production candidate only when results support the choice; otherwise state what additional evidence is needed.

**Completion checks**

- Cross-model results include paired sample sizes and model/prompt versions.
- No paid model, paid tier, purchased credits, or paid fallback is used.
- Model availability or quota constraints are clearly reported if they prevent a complete comparison.

**Exploratory run completed; quality comparison and selection pending**

- The first 40 IDs from the locked 41-record holdout were run through both providers using prompt `language_and_tone.v1`; the ID-only list is [`docs/model_comparison_sample.csv`](docs/model_comparison_sample.csv). Provider calls used only minimized/PII-redacted user and assistant message text after explicit user authorization.
- Groq `openai/gpt-oss-20b`: 10 schema-valid results and 30 `model_rate_limited` errors. OpenRouter `nvidia/nemotron-3.5-lightning:free`: 40 `invalid_model_output` errors. A first OpenRouter candidate returned 429 on a synthetic probe and was not included in the dataset comparison.
- The resulting comparison is operationally inconclusive: zero paired valid judgments, no human labels, no accuracy/agreement metrics, and no model selected. See [`reports/step8_model_comparison.md`](reports/step8_model_comparison.md). Do not claim model performance from this partial run.

### 9. Document operation and maintenance

**Work**

- Complete `README.md` with setup, input format, commands, outputs, test/lint instructions, and limitations.
- Document evaluator definitions, policy mapping, calibration, model configuration, and result schema.
- Explain how to update the system for policy versions, schema changes, model changes, and new conversation cohorts.

**Completion checks**

- A reviewer can reproduce the documented workflow from a clean checkout using free tools.
- Version changes update affected code, tests, prompts, and documentation together.

**Implemented**

- Added [`docs/operations.md`](docs/operations.md) with installation, offline/model runbooks, quotas, cache behavior, output contracts, calibration/holdout rules, troubleshooting, and maintenance checks.
- Updated README, tools, evaluator documentation, and current status to match the actual CLI defaults and Step 8 operational outcome.

### 10. Produce final submission materials

**Work**

- Write the report in a format that stays within two pages and summarizes evaluator coverage, calibration, ranked findings, model comparison, and limitations.
- Prepare full exports of the actual AI chats used in the work, plus a short manifest identifying each export. Do not fabricate or substitute summaries for full exports.
- Verify that results in the report match reproducible outputs and that required files are present.

**Completion checks**

- Every item in `BRIEF.md` is covered by a deliverable.
- The report is no longer than two pages.
- AI chat exports are complete, authentic, and separate from the report.
- Final review checks for secrets, unnecessary sensitive data, missing instructions, and unsupported claims.

**Report prepared; chat export and validation items pending**

- Added [`reports/final_report.md`](reports/final_report.md) as the concise assignment report and [`reports/step8_model_comparison.md`](reports/step8_model_comparison.md) as its detailed model-run support.
- The report does not claim calibrated root causes or model accuracy. Independent human labels/adjudication remain needed.
- Complete authentic AI chat exports were not available from the local workspace tools and are not fabricated or replaced with summaries. Export them from the chat application before submission.

## Planned repository layout

```text
.
├── BRIEF.md
├── policy.md
├── rules.md
├── tools.md
├── goals.md
├── README.md
├── pyproject.toml
├── src/
│   └── shopease_eval/
├── tests/
├── reports/
│   └── final_report.md
└── outputs/                 # generated; ignore unless a required result is intentionally submitted
```

AI chat exports should be stored in a clearly named submission location once exported, following any assignment size or format constraints.

## Current status

- Assignment inputs, `rules.md`, and `tools.md` are present at the repository root.
- Local Git is initialized on `main` and `origin` points to `https://github.com/aarav0180/inin.git`.
- The repository is connected to `origin`; Step 7 was pushed at commit `f822b85`.
- Step 1 (project metadata, dependency groups, ignore rules, package skeleton, and CLI contract documentation) is complete.
- Step 2 (input audit, schema documentation, and reproducible split manifest) is complete.
- Step 3 (ten policy-mapped evaluator specifications, shared result contract, and catalog contract tests) is complete.
- Step 4 (strict JSONL loading, immutable normalization, tool trace linking, evaluator protocol/runner, denominator-aware aggregation, trace-integrity diagnostic, and CLI/output writing) is complete.
- Step 6's annotation/calibration workflow is implemented, but human labels and measured calibration remain pending. Step 7 has a preliminary v0.1 deterministic evaluation and candidate findings. Step 8 has an inconclusive exploratory model trial; no model is selected. Step 9 documentation and a Step 10 report are prepared, but calibration and authentic AI chat exports remain outstanding. Focused tests are run after each completed feature, with the full suite run again during final verification.
- After each completed step, the focused tests and reviewed changes are to be committed and pushed to `origin` under the user's standing instruction.
- The deterministic CLI and tests need no Groq or OpenRouter API keys. Step 5's optional model judge is implemented; keys are configured locally, but a provider/model must be selected and `--model-judge` explicitly enabled before any model request. Do not send keys in chat.
- Step 4 verification: 18 tests passed; Ruff lint and format checks passed. The CLI processed all 200 supplied conversations and emitted 200 trace diagnostic results (185 `PASS`, 12 `NOT_APPLICABLE`, 3 `INSUFFICIENT_EVIDENCE`). These are trace-integrity outcomes only, not policy evaluator scores.
- Step 7 verification: 46 tests passed; Ruff lint and format checks passed; `git diff --check` passed. The CLI processed all 200 supplied conversations with ten evaluators (2,000 rows) and zero evaluator errors. Policy findings remain provisional pending independent human calibration.
- Step 8 verification: paired runs attempted on 40 locked holdout records. Groq returned 10 valid judgments/30 rate-limit errors; OpenRouter returned 40 invalid-model-output errors. No quality comparison is possible without valid paired outputs and human labels.
- Step 9 verification: operations runbook and README updated. Step 10 report files prepared; authentic chat export and human calibration remain required submission items.
- Final verification for the Step 8–10 documentation/sample feature: 47 tests passed; the focused holdout-manifest regression passed; Ruff lint and format checks passed; `git diff --check` passed.
