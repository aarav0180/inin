# ShopEase Chatbot Evaluator

This project evaluates ShopEase support chatbot conversations against [`policy.md`](policy.md). It provides an offline deterministic evaluator suite and an opt-in language/tone judge using Groq or OpenRouter free models. See [`docs/operations.md`](docs/operations.md) for setup, commands, interpretation, and maintenance.

## Current status

Steps 1–7 built the evaluator, annotation workflow, and preliminary policy analysis. Step 8's 40-record model trial is inconclusive: Groq produced 10 schema-valid results and 30 rate-limit errors; OpenRouter produced 40 invalid outputs. No model is selected. Step 9's operating documentation and Step 10's reports are prepared, but human calibration and authentic AI chat exports remain outstanding.

By default the CLI runs `trace_integrity` plus nine deterministic v0.1 policy evaluators. On the supplied data it produced 2,000 evaluator rows across 200 conversations with no evaluator errors. The trace diagnostic found 185 complete traces, 12 conversations with no tool events (not applicable), and 3 incomplete tool traces. Policy outcomes are preliminary candidate signals pending human calibration; trace-quality outcomes are not chatbot quality scores. The language/tone model judge is opt-in via `--model-judge`.

## Project files

- `BRIEF.md` — assignment requirements.
- `policy.md` — ShopEase chatbot policy and tool rules.
- `conversations.jsonl` — supplied synthetic conversation dataset.
- `rules.md` — project coding and maintenance rules.
- `tools.md` — selected free tools and framework constraints.
- `goals.md` — implementation sequence and completion checks.
- `docs/data_audit.md` — aggregate schema, event, cohort, and data-quality audit.
- `docs/sampling_protocol.md` — frozen development/calibration/holdout protocol.
- `docs/data_split_manifest.csv` — conversation IDs and assigned split for the supplied dataset fingerprint.
- `docs/human_annotation_guide.md` — independent review rubric aligned with policy 3.2 and all ten evaluator scopes.
- `docs/annotation_sample.csv` — ID-only list of the frozen 31-record calibration and 41-record holdout cohorts.
- `docs/model_comparison_sample.csv` — ID-only record of the first 40 locked holdout IDs used by the Step 8 paired trial.
- `docs/human_annotations_template.csv` and `docs/adjudications_template.csv` — blank human-labeling templates.
- `reports/step7_policy_evaluation.md` — preliminary policy and trace analysis with evidence-linked candidate findings and explicit calibration limits.
- `reports/step8_model_comparison.md` — model-run results, provider limits, and the reasons no model was selected.
- `reports/final_report.md` — concise submission report; read with its supporting reports for complete analysis.
- `docs/operations.md` — setup, runbook, model configuration, result interpretation, and maintenance guide.
- `docs/evaluator_catalog.md` — evaluator rationale, shared outcome contract, and interpretation notes.
- `src/shopease_eval/evaluator_catalog.json` — versioned, machine-readable evaluator specifications.

## Requirements and installation

- Python 3.11 or later.
- The core evaluator is intended to use the Python standard library and run offline.
- Model evaluation is optional and requires a Groq and/or OpenRouter API key for the provider being used. Only free models will be used.

Create and activate a virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Install the project and local development tools:

```powershell
python -m pip install -e ".[dev]"
```

Install optional provider SDKs when preparing for model-based evaluation:

```powershell
python -m pip install -e ".[llm]"
```

The project metadata declares bounded dependency versions.

## Input and command-line contract

Run the offline evaluator suite with:

```powershell
shopease-eval --input .\conversations.jsonl --output-dir .\outputs\run-name
```

Input must be UTF-8 JSONL, with one conversation object per non-empty line. Each record is expected to include a conversation ID and a `messages` array; top-level metadata and message/tool fields follow the supplied data shape. The runner will report malformed records clearly and will not silently skip them.

The runner does not modify the input file. The output directory contains:

- `results.jsonl` — per-conversation, per-evaluator outcomes with evaluator version, status, concise evidence, and explicit errors where applicable.
- `summary.json` — aggregate counts and rates with denominators and exclusions.

By default the CLI runs offline with nine deterministic policy evaluators and a trace-integrity diagnostic. Add `--model-judge` only when a language/tone judgment is needed; it sends minimized, PII-redacted user/assistant text to the selected provider. Results include provider/model metadata. Generated run output is ignored by Git under `/outputs/`.

## Model providers and credentials

Copy [`.env.example`](.env.example) to `.env` and add provider keys there; this local `.env` is ignored by Git. To make a model call, choose a provider and a currently available free model ID, then opt in, for example:

```powershell
shopease-eval --input .\conversations.jsonl --output-dir .\outputs\language-tone --model-judge --provider groq --model-id openai/gpt-oss-20b
```

For OpenRouter, use a currently available `:free` model ID. The local rolling request cap defaults to 40 attempts per provider and can be lowered with `--model-request-budget`. Cache hits do not spend requests. Check account quotas and model availability before a run. No paid fallback is configured. Never send keys in chat or commit them. Deterministic runs and tests remain offline.

## Tests and code checks

Tests are added and run after each completed feature, then the full suite is run again at final verification. The intended checks are:

```powershell
pytest
ruff check .
ruff format --check .
```

Tests mock provider calls; no live model request is needed to run them.

After human reviewers complete independent annotations and adjudication, run `shopease-calibrate` to calculate human agreement and compare evaluator results. It reports calibration metrics only from submitted labels and excludes holdout by default; see [`docs/human_annotation_guide.md`](docs/human_annotation_guide.md).

## Privacy and evidence

The supplied conversations are synthetic but include order/customer-shaped fields. Keep generated reports focused on conversation IDs, evaluator reason codes, and minimized evidence. When a user-authorized optional model judgment requires conversation text, send only the minimum text needed to Groq or OpenRouter.

The model comparison and policy findings remain provisional until two reviewers label the calibration cohort and disagreements are adjudicated. The final report also lists the authentic AI chat exports as outstanding; summaries are not substitutes for complete exports.
