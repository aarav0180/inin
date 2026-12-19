# ShopEase Chatbot Evaluator

This project evaluates ShopEase support chatbot conversations against the policy in [`policy.md`](policy.md). It is being implemented in the stages listed in [`goals.md`](goals.md). The intended evaluators will be policy-grounded and evidence-producing: deterministic checks will cover facts available in messages and tool events, with Groq Free Plan judgments reserved for language qualities that need model interpretation.

## Current status

Steps 1–3 are complete. The policy-mapped evaluator catalog is specified; the evaluation engine and command-line runner are planned for later steps and are not available yet.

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
- Groq model evaluation is optional and requires an account/API key on the Free Plan.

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

Install the optional Groq integration only when needed:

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

The CLI and these outputs will be implemented in a later project step. Generated run output is ignored by Git under `/outputs/`.

## Groq and credentials

Groq calls will be opt-in. Set `GROQ_API_KEY` in the local environment; never commit it or include it in logs. Select a model that the account's Free Plan currently exposes and set the model ID through configuration or a CLI option. Free-tier quotas and model availability can change; see [`tools.md`](tools.md) and verify the current limits in the Groq Console before a model run. Deterministic evaluators, aggregation, and tests will have an offline path.

## Tests and code checks

Tests will be added in `tests/` as the implementation is built and run together at the final verification step, as requested. The intended final checks are:

```powershell
pytest
ruff check .
ruff format --check .
```

These checks are documented for the completed project; they have not been run during Step 1.

## Privacy and evidence

The supplied conversations are synthetic but include order/customer-shaped fields. Keep generated reports focused on conversation IDs, evaluator reason codes, and minimized evidence. Do not send conversation data to Groq unless the optional model evaluator requires that specific text.
