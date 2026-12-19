# ShopEase Chatbot Evaluator

This project evaluates ShopEase support chatbot conversations against the policy in [`policy.md`](policy.md). It is being implemented in the stages listed in [`goals.md`](goals.md). Evaluators are policy-grounded and evidence-producing: deterministic checks cover facts available in messages and tool events, with optional Groq or OpenRouter free-model judgments reserved for language qualities that need interpretation.

## Current status

Steps 1–4 are complete. The offline pipeline, evaluator interface, aggregation, and command-line runner are available. The ten policy evaluators are specified, but their business-policy scoring logic and hosted model adapters are planned for later steps.

The current CLI runs the operational `trace_integrity` diagnostic only. On the supplied data it produced 185 complete traces, 12 conversations with no tool events (not applicable), and 3 incomplete tool traces. These are trace-quality outcomes, not chatbot policy-compliance or customer-quality scores.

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

Install the optional provider SDKs only when you are ready for model-based evaluation:

```powershell
python -m pip install -e ".[llm]"
```

The project metadata declares bounded dependency versions. A tested lock file will be added with the implementation and final verification.

## Input and command-line contract

The runner will accept one input option and one output directory option:

```powershell
shopease-eval --input .\conversations.jsonl --output-dir .\outputs\run-name
```

Input must be UTF-8 JSONL, with one conversation object per non-empty line. Each record is expected to include a conversation ID and a `messages` array; top-level metadata and message/tool fields follow the supplied data shape. The runner will report malformed records clearly and will not silently skip them.

The runner will not modify the input file. The output directory will be created for that run and will contain:

- `results.jsonl` — per-conversation, per-evaluator outcomes with evaluator version, status, concise evidence, and explicit errors where applicable.
- `summary.json` — aggregate counts and rates with denominators and exclusions.

The current CLI runs a trace-integrity diagnostic. Later steps will register the ten policy evaluators with the same runner. Generated run output is ignored by Git under `/outputs/`.

## Model providers and credentials

Step 4 (the offline evaluator pipeline) does not need either API key. Add `GROQ_API_KEY` and/or `OPENROUTER_API_KEY` locally when we begin Step 5 and implement optional model judgments; no key is needed to develop or run deterministic checks. Never send keys in chat or commit them. Use free model IDs only, and verify current model availability and quotas in each provider's console. OpenRouter's `openrouter/free` router changes its selected model, so use pinned `:free` model IDs for reproducible comparisons. See [`tools.md`](tools.md) for current provider constraints. The deterministic pipeline and tests work offline.

## Tests and code checks

Tests are added and run after each completed feature, then the full suite is run again at final verification. The intended checks are:

```powershell
pytest
ruff check .
ruff format --check .
```

The focused suite currently has 18 passing tests. Ruff lint and format checks also pass for the current implementation.

## Privacy and evidence

The supplied conversations are synthetic but include order/customer-shaped fields. Keep generated reports focused on conversation IDs, evaluator reason codes, and minimized evidence. When a user-authorized optional model judgment requires conversation text, send only the minimum text needed to Groq or OpenRouter.
