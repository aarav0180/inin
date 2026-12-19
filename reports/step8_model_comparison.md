# Step 8 Model Comparison — Operational Trial

**Run date:** 19 December 2026  
**Dataset fingerprint:** `228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad`  
**Policy:** ShopEase v3.2  
**Judge prompt:** `language_and_tone.v1`; evaluator `language_and_tone` v0.1  
**Comparison sample:** first 40 holdout IDs, in the frozen sample order; ID-only list in [`../docs/model_comparison_sample.csv`](../docs/model_comparison_sample.csv). The original holdout contains 41 records. Each provider received the same 40 conversations. The judge sends only redacted, minimized user/assistant text. The user explicitly authorized the external provider calls for this comparison.

## Results

| Provider/model | Catalog cost at run time | Attempted | Schema-valid result | `ERROR` | Main error |
|---|---:|---:|---:|---:|---|
| Groq `openai/gpt-oss-20b` | Free-tier quota | 40 | 10 | 30 | `model_rate_limited` (30) |
| OpenRouter `nvidia/nemotron-3.5-lightning:free` | $0 input / $0 output | 40 | 0 | 40 | `invalid_model_output` (40) |

Observed wall time was 14.6 seconds for Groq and approximately 2 minutes 48 seconds for OpenRouter. The current result schema does not record per-request latency, and the OpenRouter batch includes provider response delays; these timings are operational observations, not a latency benchmark.

Groq's ten valid outputs all returned `PASS`; the other 30 requests were rate-limited. The run accumulated 5,438 input and 1,319 output tokens across successful responses. That all-PASS subset must not be read as a quality score: it is only ten of 40 records, selected by sequential request order and potentially biased by timing. Groq's official free-tier table listed a 10 requests/minute and 100 requests/day limit for this model at the time of the run; the rapid serial batch exceeded the per-minute rate. See [Groq rate limits](https://console.groq.com/docs/rate-limits).

OpenRouter's synthetic endpoint probes showed that the account and pinned free endpoint could serve a completion, but all 40 real judge responses failed the evaluator's strict JSON/schema validation. The raw invalid completions are intentionally not persisted. The current report can therefore identify output-contract incompatibility, but cannot determine whether this model's judgments were semantically correct. The model's catalog prices were both zero, and no paid fallback was configured. OpenRouter documents free-variant limits of up to 20 requests/minute and 50/day for accounts on the no-purchase free allowance; see [its free model catalog and limits](https://openrouter.ai/collections/free-models).

A first OpenRouter candidate, `z-ai/glm-5.3:free`, returned HTTP 429 during a synthetic probe and was not used for the conversation batch. The selected alternative, `nvidia/nemotron-3.5-lightning:free`, passed a synthetic 400-token structured-output probe, but failed schema validation on all 40 dataset judgments. A 64-token synthetic probe was empty due to its output-length limit; the successful synthetic probe used the evaluator's 400-token cap.

## Interpretation and decision

There are **zero paired valid judgments** between the two providers: only ten Groq outputs were valid and no OpenRouter outputs were valid. Therefore, there is no defensible paired agreement statistic, human accuracy metric, quality ranking, or production recommendation from this run. The error rates are operational observations on this sample and configuration, not stable provider-level rates.

Human calibration labels for the 31-record calibration cohort remain absent. No precision, recall, F1, kappa, or safety-critical false-negative rate can be reported. Even if the provider outputs had been valid, correctness would remain unmeasured. Do not tune on the holdout: first collect independent labels, repair rate pacing and structured-output compatibility using synthetic fixtures, freeze the prompt/adapter versions, then rerun the holdout within account quotas.

## Reproduction

The source conversations remain unchanged. The local run input was generated from the first 40 holdout IDs in the frozen manifest; the source JSONL is filtered by those IDs and written under ignored `outputs/step8_holdout_40.jsonl`. Run commands used a shared ignored cache so each provider's uncached request counter remained active:

Recreate the filtered input in manifest order using the code in the “Calibration and holdout” section of [`../docs/operations.md`](../docs/operations.md).

```powershell
shopease-eval --input .\outputs\step8_holdout_40.jsonl --output-dir .\outputs\step8-groq --model-judge --provider groq --model-id openai/gpt-oss-20b --model-request-budget 40 --cache-path .\outputs\step8-model-cache.sqlite3
shopease-eval --input .\outputs\step8_holdout_40.jsonl --output-dir .\outputs\step8-openrouter --model-judge --provider openrouter --model-id nvidia/nemotron-3.5-lightning:free --model-request-budget 40 --cache-path .\outputs\step8-model-cache.sqlite3
```

The generated run outputs, cache, and filtered input are ignored by Git. Reconstruct the same record subset from the source data using the ID-only list and dataset fingerprint above. No keys, model prompts/responses, or transcript content are included in this report.
