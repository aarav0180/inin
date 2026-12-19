# Operations and Maintenance

This guide is the runbook for the ShopEase evaluator. Policy rules come from [`../policy.md`](../policy.md); evaluator definitions and outcome contracts are in [`evaluator_catalog.md`](evaluator_catalog.md). The supplied data has fingerprint `228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad`.

## Environment setup

Use Python 3.11 or later. From the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Install optional provider SDKs only for a model-judge run:

```powershell
python -m pip install -e ".[llm]"
Copy-Item .env.example .env
```

Put active keys in the ignored local `.env`. Set `GROQ_MODEL_ID` or `OPENROUTER_MODEL_ID` to a currently available free model ID, and set `JUDGE_PROVIDER` when using environment defaults. Never commit, print, or send keys in a prompt. Provider/model can also be passed explicitly on the CLI.

## Deterministic evaluation

The default path is offline and makes no model requests:

```powershell
shopease-eval --input .\conversations.jsonl --output-dir .\outputs\baseline
```

It runs the nine deterministic v0.1 policy evaluators plus `trace_integrity` v1.0. Output directories must be new or empty. `results.jsonl` contains one result per conversation/evaluator; `summary.json` contains denominator-aware aggregate counts. Inputs are not modified. Generated output and caches belong under ignored `outputs/` or `.model-cache/`, not in source control.

## Optional model judgment

Only `language_and_tone` uses a model. Enable it explicitly and use a pinned free model:

```powershell
shopease-eval --input .\conversations.jsonl --output-dir .\outputs\language-tone --model-judge --provider groq --model-id openai/gpt-oss-20b --model-request-budget 20
```

For OpenRouter, choose a currently listed model ID ending in `:free`, for example only if it is still listed and priced at zero:

```powershell
shopease-eval --input .\conversations.jsonl --output-dir .\outputs\language-tone-openrouter --model-judge --provider openrouter --model-id nvidia/nemotron-3.5-lightning:free --model-request-budget 20
```

The model judge removes common PII/order identifiers, truncates messages, excludes tool payloads, and uses only user/assistant text. It reserves uncached requests against a persistent rolling 24-hour local cap (default maximum 40 per provider). Cache hits do not make requests. A local cap does not report the provider's remaining quota. Check the provider dashboard and current free-model listing first; use no paid fallback. On 19 December 2026, this project observed Groq `openai/gpt-oss-20b` at 10 requests/minute and 100/day on the free tier, and OpenRouter's `:free` pool at up to 20/minute and 50/day; these provider limits can change. See [Groq rate limits](https://console.groq.com/docs/rate-limits) and [OpenRouter free model limits](https://openrouter.ai/collections/free-models).

Model outputs are strict-schema validated. Rate limiting, empty/invalid output, provider errors, and local budget exhaustion are `ERROR`, never `PASS`. Cache stores validated results and safe metadata only; malformed outputs are not cached. Do not rerun a failed batch by resetting the cache or switching to a paid model to evade a limit.

## Calibration and holdout

Use the ID-only frozen split in [`data_split_manifest.csv`](data_split_manifest.csv), and the sampling protocol in [`sampling_protocol.md`](sampling_protocol.md). Two reviewers label the calibration cohort independently using [`human_annotation_guide.md`](human_annotation_guide.md), then record disagreements in the adjudication template. Run:

```powershell
shopease-calibrate --help
```

Do not tune rules/prompts on the holdout. Freeze evaluator/prompt versions before reporting holdout metrics. The CLI cannot calculate meaningful precision, recall, F1, or agreement until real adjudicated labels are supplied; it must not infer them from model agreement.

The Step 8 trial selected the first 40 holdout IDs in [`model_comparison_sample.csv`](model_comparison_sample.csv). To recreate its ignored input file in that order:

```powershell
@'
import csv, json
from pathlib import Path
ids = [row["conversation_id"] for row in csv.DictReader(Path("docs/model_comparison_sample.csv").open(encoding="utf-8", newline=""))]
records = {json.loads(line)["conversation_id"]: line for line in Path("conversations.jsonl").read_text(encoding="utf-8").splitlines()}
assert len(ids) == 40 and all(item in records for item in ids)
out = Path("outputs/step8_holdout_40.jsonl")
out.parent.mkdir(exist_ok=True)
out.write_text("\n".join(records[item] for item in ids) + "\n", encoding="utf-8")
'@ | .\.venv\Scripts\python.exe -
```

## Tests and release checks

```powershell
pytest -q
ruff check .
ruff format --check .
git diff --check
```

Provider tests are mocked and require no credentials or network. After a policy, schema, prompt, or model change, update the catalog/version, tests, report and this guide. Run focused tests with the feature, then the full suite before a release. Commit/push only reviewed source, tests, and safe documentation; exclude `.env`, model caches, raw generated outputs, and unnecessary conversation data.

## Troubleshooting

| Symptom | Meaning and response |
|---|---|
| `provider_auth_failed` or endpoint 401/403 | Check that the correct active key is in the local `.env`, the provider account permits API access, and no stale process variable overrides it. Never print the key while debugging. |
| `model_rate_limited` or HTTP 429 | Stop the batch, respect the provider's reset/headers, and resume only within both provider quota and local request cap. Failed requests may count toward free limits. |
| `model_unavailable` or HTTP 404 | Confirm the exact model ID and that it is currently free and callable. Do not let the router silently fall back to a paid model. |
| `invalid_model_output` | Preserve it as an evaluator error. Review the prompt/model compatibility, add a mocked regression test, and rerun only when quota allows. |
| `local_request_budget_exhausted` | Reuse the cache and wait for the 24-hour window; never delete/replace the cache to reset the guard for the same campaign. |

## Current known limitations

The deterministic policy evaluators are provisional v0.1 and have not been calibrated against human labels. The current paired model run is operationally inconclusive: Groq had rate-limit errors and OpenRouter did not produce outputs accepted by the strict language/tone schema. No production model is selected. Complete human calibration, improve the model adapter based on controlled synthetic/mock tests, and rerun the untouched holdout before claiming accuracy or production readiness.
