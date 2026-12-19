# Evaluation Sampling and Holdout Protocol

## Purpose

Freeze a repeatable split before evaluator or prompt tuning. The manifest separates evaluator development, human calibration, and a final untouched holdout. A conversation ID belongs to exactly one split so messages from one conversation cannot leak across sets.

## Locked input

This manifest is for `conversations.jsonl` with SHA-256:

```text
228b175112cff21de695c985822bafd6d1d7243caf86932226601916f75d7bad
```

If the input file's digest differs, do not silently reuse this manifest. Re-audit the new input and create a newly versioned split plan before tuning.

## Deterministic assignment

The exact assignments are in [`data_split_manifest.csv`](data_split_manifest.csv). Reproduce them as follows:

1. Group conversations by `bot_version` and `end_reason`.
2. Within each group, sort by the ascending SHA-256 digest of the UTF-8 string `shopease-v1\0{conversation_id}`; `\0` means one NUL byte between the seed and ID. Use `conversation_id` ascending as a tie-breaker.
3. Assign the first `max(1, floor(group_size * 0.20 + 0.5))` conversations to `holdout`.
4. From the remaining hash-sorted conversations in that group, assign the first `floor(remaining_size * 0.20 + 0.5)` to `human_calibration`.
5. Assign all remaining conversations to `development`.

The rounding rule is round-half-up; for non-negative integer `n`, compute `floor(n * 0.20 + 0.5)` as `(n * 20 + 50) // 100`. The minimum one holdout record per non-empty stratum keeps each observed version/end-reason stratum represented. Do not hand-edit assignments.

## Current split sizes

| Split | Conversations | Use |
|---|---:|---|
| `development` | 128 | Explore recurring issues, implement deterministic checks, and refine evaluator definitions. |
| `human_calibration` | 31 | Collect human labels to clarify rubric interpretation and tune evaluator or prompt behavior. Do not report final unbiased agreement from this tuning set. |
| `holdout` | 41 | Keep untouched until evaluator and prompts are frozen. Obtain independent human labels and use once for final agreement and paired model comparison. Do not tune thresholds or prompts using its labels/results. |

The split is stratified only by `bot_version` and `end_reason`, the two existing metadata fields relevant to cohort balance. Small strata remain small; per-stratum rates are descriptive and should include counts. Language and intent labels do not exist in the input metadata and are not used for split assignment.

## Annotation and leakage controls

- Human reviewers should label conversations independently using a policy-grounded rubric before seeing evaluator or model judgments. Adjudicate disagreements and preserve the original labels and adjudicated label separately.
- Use `human_calibration` labels to resolve rubric ambiguity or tune evaluator prompts/thresholds. Version each change.
- Keep holdout labels inaccessible to the tuning workflow until the evaluator versions are frozen. Evaluate the frozen version once; any change motivated by holdout findings requires a new independent sample for an unbiased estimate.
- Run competing Groq models on identical holdout conversations, evaluator versions, and prompts. The holdout is for comparison only after the prompt is locked.
- Record manifest version, dataset digest, split method/seed, evaluator version, prompt version, and model ID with each reported metric.
- Do not use the original 200 conversations as if they were all an independent test set after tuning on them.

This protocol defines a reproducible split; it does not claim that human annotations or model-agreement measurements have already been collected.
