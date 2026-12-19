# Implementation Goals

## Project objective

Build a reproducible, maintainable evaluation system for the ShopEase support chatbot. It should assess policy compliance and customer experience, produce evidence-backed findings from the supplied 200 conversations, compare available models, and be runnable on new JSONL conversation data.

## Constraints and working agreements

- Follow `BRIEF.md`, `policy.md`, `rules.md`, and `tools.md` as the project requirements and source of truth.
- Use Python and free local development tools. Groq is the only hosted model provider; use only models and quotas available on its Free Plan. Keep hosted model calls optional and configurable.
- Use deterministic checks for facts available in conversation and tool records. Use an LLM judge only where language understanding is needed.
- Do not represent unverified or unmeasured results as findings. Distinguish pass, fail, not applicable, insufficient evidence, and evaluator error.
- Add focused tests in `tests/` as each feature is implemented. Keep fixtures synthetic or minimized.
- Preserve the supplied data. Keep API keys out of source control. After each completed step, run its focused tests, inspect the changes, then commit and push to the configured GitHub remote as the user has authorized. Exclude credentials, unnecessary generated output, and unrelated files.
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
- Keep exact tool and policy checks deterministic where possible; reserve Groq judgments for subjective language quality or ambiguous intent.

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

### 5. Add the optional Groq model judge

**Work**

- Add an opt-in Groq integration using an environment variable for `GROQ_API_KEY` and a configurable model ID.
- At run time, confirm the selected model is available under the account's Free Plan; do not assume a model ID or quota stays available.
- Use a versioned prompt and strict structured output validation. Cache completed judgments and support resumable runs.
- Handle rate limits, unavailable models, malformed outputs, and API failures as explicit errors. Respect free-tier quotas and avoid paid billing.

**Completion checks**

- The default evaluator run makes no network calls.
- Tests mock the API and verify successful, malformed, rate-limited, and failed responses.
- No secret or unnecessary conversation content is written to logs.

### 6. Establish human calibration and drift monitoring

**Work**

- Create a human annotation guide with policy-grounded label definitions and examples.
- Select a stratified sample across intent, bot version, outcome, and language for independent human review; keep a separate holdout from any prompt tuning.
- Compare evaluator outcomes with adjudicated human labels using confusion matrices, precision, recall, F1, and agreement statistics where appropriate. Include sample sizes and uncertainty.
- Define review thresholds, periodic audits, change-triggered recalibration, disagreement review, and evaluator versioning.

**Completion checks**

- Calibration results are reported only for judgments actually collected.
- The method explains how disagreement is adjudicated and how evaluator changes are validated on holdout data.
- A drift response identifies who reviews changes, what is paused, and how revised versions are released.

### 7. Evaluate the 200 supplied conversations and verify root causes

**Work**

- Run the finalized evaluators and create conversation-level evidence outputs plus aggregate summaries.
- Group failures into actionable root-cause categories, rank them by verified frequency and severity, and include denominators.
- Review representative evidence and check that each proposed root cause recurs across conversations rather than relying on one example.
- Separate confirmed findings from weak signals, evaluator uncertainty, and data limitations.

**Completion checks**

- Every ranked finding has reproducible counts, evidence references, and a clear explanation of how it was verified.
- Rates are compared only across comparable cohorts, including bot versions where relevant.
- Findings do not overstate causality beyond what conversation logs support.

### 8. Compare available Groq models and select a production candidate

**Work**

- Identify models currently available on the Free Plan and record the model IDs and quota information shown in the Groq Console at evaluation time.
- Run the same prompts and held-out sample against each available candidate, using identical inputs and evaluator versions.
- Compare agreement with human labels, safety-critical error rates, consistency, latency, failure rate, and free-tier feasibility.
- Recommend a production candidate only when results support the choice; otherwise state what additional evidence is needed.

**Completion checks**

- Cross-model results include paired sample sizes and model/prompt versions.
- No paid model or paid Groq tier is used.
- Model availability or quota constraints are clearly reported if they prevent a complete comparison.

### 9. Document operation and maintenance

**Work**

- Complete `README.md` with setup, input format, commands, outputs, test/lint instructions, and limitations.
- Document evaluator definitions, policy mapping, calibration, model configuration, and result schema.
- Explain how to update the system for policy versions, schema changes, model changes, and new conversation cohorts.

**Completion checks**

- A reviewer can reproduce the documented workflow from a clean checkout using free tools.
- Version changes update affected code, tests, prompts, and documentation together.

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
- The remote repository was confirmed empty when connected. No commit or push has been made.
- Step 1 (project metadata, dependency groups, ignore rules, package skeleton, and CLI contract documentation) is complete.
- Step 2 (input audit, schema documentation, and reproducible split manifest) is complete.
- Step 3 (ten policy-mapped evaluator specifications, shared result contract, and catalog contract tests) is complete.
- Steps 4–10 remain planned. Focused tests are now run after each completed feature, with the full suite run again during final verification.
- After each completed step, the focused tests and reviewed changes are to be committed and pushed to `origin` under the user's standing instruction.
