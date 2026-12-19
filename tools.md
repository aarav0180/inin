# Project Tools and Frameworks

This project will use free and open-source local development tools. Groq and OpenRouter are the only hosted model providers planned. Hosted inference must use models that are genuinely available at no charge on the provider's free offering. Do not buy credits, enable paid billing, use paid model IDs, or configure paid fallbacks.

> Groq's model catalog and free-tier quotas can change. Check the current model availability and limits in the Groq Console before each evaluation run. The model IDs below are configurable examples, not a promise that every account will have access to them.

## Selected stack

| Tool/framework | Purpose | Use in this project |
|---|---|---|
| Python 3.11+ | Implementation language | Evaluator logic, data processing, analysis, and command-line runner. |
| Python standard library | Core utilities | JSONL parsing one line at a time with `json`, `argparse` CLI, `csv`/`statistics` reporting, dates, logging, and configuration from environment variables or a local `.env` file. Avoid extra dependencies where the standard library is sufficient. |
| pytest | Automated tests | Unit and regression tests in `tests/`; use local synthetic fixtures and mock all provider calls. |
| Ruff | Formatting and linting | Consistent formatting, common error checks, and import cleanup. Run locally; do not require a paid hosted quality service. |
| Groq Cloud Free Plan + official `groq` Python SDK | Optional model-based evaluation | Use only for judgment tasks that need language understanding, such as tone or multilingual response quality. Keep exact policy/tool checks deterministic in Python where possible. |
| OpenRouter Free offering + official OpenAI Python SDK | Optional model-based evaluation and comparison | Use pinned `:free` model variants for reproducible comparisons, or `openrouter/free` for exploratory routing. The router may choose a different model per request, so capture the actual returned model. |
| Git | Version control | Track code, evaluator changes, and documentation. Do not commit API keys or unnecessary conversation data. |
| Visual Studio Code (optional) | Local editor | Free editor for Python, Markdown, and Git work. Any editor may be used. |
| Markdown | Documentation and report source | `README.md`, this file, evaluator documentation, and the final report. |

No web application framework, database, paid analytics platform, or agent orchestration framework is planned. The assignment needs a reproducible batch evaluator, so these would add setup without improving the required deliverables.

## Hosted model use: Groq and OpenRouter

- Use only models exposed at no charge by Groq Free Plan or OpenRouter's free-model offering. Keep `GROQ_API_KEY` and `OPENROUTER_API_KEY` in local environment variables; never put them in source files, notebooks, logs, or exports.
- Configure provider and model ID through environment variables or CLI options rather than hard-coding them. The implementation allowlists general chat models currently shown on Groq's Free Plan (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `openai/gpt-oss-safeguard-20b`, and `qwen/qwen3.8-27b`); Groq model availability and free quotas must still be checked in the account Console before each run. OpenRouter's free model catalog changes; free variants use a `:free` suffix. Check its current catalog before a run.
- Pin an individual free model ID for repeatable comparisons. `openrouter/free` routes requests among compatible free models; use it only for exploratory runs and capture the actual model returned for each request.
- For model comparison, run the same held-out conversations and prompts through each available free model. Save provider, exact model ID, prompt/evaluator version, timestamp, and result metadata so scores can be reproduced.
- First run and validate deterministic evaluators without any API calls. Make model-based evaluation opt-in and cache completed judgments locally so reruns do not spend free quota.
- The CLI reserves uncached requests against a local rolling 24-hour cap of 40 attempts per provider by default; `--model-request-budget` can lower this cap to 1–40. Cache hits do not count. This local guard is not synchronized across machines and does not replace checking provider account quotas.
- Treat a rate limit, unavailable model, malformed response, or API error as an explicit evaluator error; never convert it to a pass. Retry only when appropriate and respect provider rate-limit headers.
- OpenRouter documentation checked on 19 December 2026 lists 20 requests per minute and 50 free-model requests per day for accounts that have not bought credits; failed attempts count toward the daily cap. Do not buy credits to raise the limit. Groq's exact limits are account/model-specific. Check current account quotas, batch conservatively, and make partial runs resumable. If an experiment cannot fit the free quota, reduce the sample or report the constraint; do not switch to paid usage.
- Do not send more conversation content than the evaluator needs. Keep an option to run the deterministic evaluator suite offline.

## Step 8 provider trial (19 December 2026)

Both local keys were present and the inference endpoints were exercised without printing credential values. Groq `openai/gpt-oss-20b` returned a usable response to a tiny synthetic prompt. OpenRouter authenticated and `nvidia/nemotron-3.5-lightning:free` returned a synthetic structured response at the evaluator's 400-token output cap. A different free candidate (`z-ai/glm-5.3:free`) returned HTTP 429 during its synthetic probe.

On the 40-record authorized holdout trial, Groq returned 10 schema-valid judgments and 30 rate-limit errors; OpenRouter returned 40 outputs rejected by the strict evaluator schema. These results do not support a model-quality comparison or production choice. The failures are recorded in [`reports/step8_model_comparison.md`](reports/step8_model_comparison.md). The trial used free variants only and no paid fallback. Free catalog membership and quotas change; recheck the provider dashboards before any new request.

Official Groq references:

- [Groq supported models](https://console.groq.com/docs/models)
- [Groq rate limits](https://console.groq.com/docs/rate-limits)
- [Groq Python quickstart](https://console.groq.com/docs/quickstart)
- [Groq billing FAQ](https://console.groq.com/docs/billing-faqs)
- [OpenRouter free models and limits](https://openrouter.ai/collections/free-models)
- [OpenRouter free models router](https://openrouter.ai/docs/cookbook/get-started/free-models-router-playground)
- [OpenRouter pricing and free-plan limits](https://openrouter.ai/pricing)

## Dependency policy

Keep runtime dependencies minimal. Initial dependencies should be limited to:

- `groq` — only for optional Groq API calls.
- `openai` — only for optional OpenRouter API calls, using its OpenAI-compatible API.
- `pytest` — development and automated tests.
- `ruff` — development linting and formatting.

The Python build backend uses the free `setuptools` and `wheel` packages. They are build-time requirements declared in `pyproject.toml`, not runtime evaluator dependencies.

Pin tested versions in a dependency file before delivery. Avoid adding libraries such as pandas, LangChain, or an ORM unless a concrete requirement emerges and the project documents why the added dependency is needed. The analysis and reporting for 200 conversations should be manageable with the Python standard library.

## Free-use and reproducibility rules

- Use local, free software for coding, tests, analysis, charts, and report creation.
- Do not enter payment details, buy OpenRouter credits, or upgrade a service plan for this assignment. Provider free limits and model availability are usage-capped and can change; each account Console is authoritative for current quotas.
- Keep a `.env.example` with variable names and safe placeholders only, if environment setup needs documenting. Do not commit a real `.env` file or API key.
- Model judging loads `JUDGE_PROVIDER`, provider-specific `*_MODEL_ID`, and keys from the ignored root `.env`; alternatively pass `--provider` and `--model-id`. See `.env.example` for names. The model judge requires explicit opt-in with `--model-judge`.
- Record each model ID and relevant configuration in evaluation output. Fix random seeds for any sampling and preserve the sampled conversation IDs.
- Provide a no-network execution path for deterministic checks, tests, and report aggregation.
