# Project Tools and Frameworks

This project will use free and open-source local development tools. Groq will be the only hosted model provider, and model calls must stay within models and quotas available on Groq's Free Plan. Do not enable paid billing or route calls to another paid provider.

> Groq's model catalog and free-tier quotas can change. Check the current model availability and limits in the Groq Console before each evaluation run. The model IDs below are configurable examples, not a promise that every account will have access to them.

## Selected stack

| Tool/framework | Purpose | Use in this project |
|---|---|---|
| Python 3.11+ | Implementation language | Evaluator logic, data processing, analysis, and command-line runner. |
| Python standard library | Core utilities | JSONL parsing one line at a time with `json`, `argparse` CLI, `csv`/`statistics` reporting, dates, logging, and configuration from environment variables. Avoid extra dependencies where the standard library is sufficient. |
| pytest | Automated tests | Unit and regression tests in `tests/`; use local synthetic fixtures and mock Groq calls. |
| Ruff | Formatting and linting | Consistent formatting, common error checks, and import cleanup. Run locally; do not require a paid hosted quality service. |
| Groq Cloud Free Plan + official `groq` Python SDK | Optional model-based evaluation | Use only for judgment tasks that need language understanding, such as tone or multilingual response quality. Keep exact policy/tool checks deterministic in Python where possible. |
| Git | Version control | Track code, evaluator changes, and documentation. Do not commit API keys or unnecessary conversation data. |
| Visual Studio Code (optional) | Local editor | Free editor for Python, Markdown, and Git work. Any editor may be used. |
| Markdown | Documentation and report source | `README.md`, this file, evaluator documentation, and the final report. |

No web application framework, database, paid analytics platform, or agent orchestration framework is planned. The assignment needs a reproducible batch evaluator, so these would add setup without improving the required deliverables.

## Groq model use

- Use Groq's Free Plan for all hosted LLM evaluation. Keep `GROQ_API_KEY` in an environment variable; never put it in source files, notebooks, logs, or exports.
- Configure the model ID through an environment variable or CLI option rather than hard-coding it. Candidate model IDs currently listed in Groq documentation include `openai/gpt-oss-20b` and `openai/gpt-oss-120b`; use only IDs that the account's Free Plan currently exposes.
- For model comparison, run the same held-out conversations and prompts through each available free model. Save model ID, prompt/evaluator version, timestamp, and result metadata so scores can be reproduced.
- First run and validate deterministic evaluators without any API calls. Make model-based evaluation opt-in and cache completed judgments locally so reruns do not spend free quota.
- Treat a rate limit, unavailable model, malformed response, or API error as an explicit evaluator error; never convert it to a pass. Retry only when appropriate and respect Groq's `Retry-After`/rate-limit response information.
- Free access has request/token limits, and available models can change. Batch conservatively, record the limits shown in the account at run time, and make partial runs resumable. If an experiment cannot fit the free quota, reduce the sample or report the constraint; do not switch to paid usage.
- Do not send more conversation content than the evaluator needs. Keep an option to run the deterministic evaluator suite offline.

Official Groq references:

- [Groq supported models](https://console.groq.com/docs/models)
- [Groq rate limits](https://console.groq.com/docs/rate-limits)
- [Groq Python quickstart](https://console.groq.com/docs/quickstart)
- [Groq billing FAQ](https://console.groq.com/docs/billing-faqs)

## Dependency policy

Keep runtime dependencies minimal. Initial dependencies should be limited to:

- `groq` — only for optional Groq API calls.
- `pytest` — development and automated tests.
- `ruff` — development linting and formatting.

Pin tested versions in a dependency file before delivery. Avoid adding libraries such as pandas, LangChain, or an ORM unless a concrete requirement emerges and the project documents why the added dependency is needed. The analysis and reporting for 200 conversations should be manageable with the Python standard library.

## Free-use and reproducibility rules

- Use local, free software for coding, tests, analysis, charts, and report creation.
- Do not enter payment details or upgrade a service plan for this assignment. Groq's free limits are usage-capped and are subject to change; the account Console is authoritative for current quotas.
- Keep a `.env.example` with variable names and safe placeholders only, if environment setup needs documenting. Do not commit a real `.env` file or API key.
- Record each model ID and relevant configuration in evaluation output. Fix random seeds for any sampling and preserve the sampled conversation IDs.
- Provide a no-network execution path for deterministic checks, tests, and report aggregation.
