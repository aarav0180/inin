"""Command-line entry point for offline conversation evaluation."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .diagnostics import TraceIntegrityEvaluator
from .engine import run_evaluators, summarize_results
from .judge import ModelJudge
from .judge_config import JudgeConfig, JudgeConfigurationError, Provider
from .llm_evaluator import LanguageAndToneEvaluator
from .loader import InputFormatError, load_jsonl
from .output import write_run_outputs
from .policy_evaluators import build_deterministic_evaluators


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shopease-eval",
        description="Run ShopEase trace and deterministic policy evaluators offline.",
    )
    parser.add_argument("--input", required=True, type=Path, help="UTF-8 JSONL conversation file")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="new or empty directory for this run's results and summary",
    )
    parser.add_argument(
        "--model-judge",
        action="store_true",
        help="enable the opt-in language/tone judge; requires a free provider/model configuration",
    )
    parser.add_argument(
        "--provider",
        choices=[provider.value for provider in Provider],
        help="model provider override (otherwise use JUDGE_PROVIDER)",
    )
    parser.add_argument(
        "--model-id",
        help="free model ID override (otherwise use the provider-specific .env setting)",
    )
    parser.add_argument(
        "--cache-path",
        type=Path,
        default=Path(".model-cache/judgments.sqlite3"),
        help="local SQLite cache used to resume validated model judgments",
    )
    parser.add_argument(
        "--model-request-budget",
        type=int,
        default=40,
        help="maximum uncached model attempts per provider in a rolling 24 hours (1–40)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        conversations = load_jsonl(args.input)
        evaluators = [TraceIntegrityEvaluator(), *build_deterministic_evaluators()]
        if args.model_judge:
            if not 1 <= args.model_request_budget <= 40:
                parser.error("--model-request-budget must be between 1 and 40")
            config = JudgeConfig.from_env(provider=args.provider, model_id=args.model_id)
            judge = ModelJudge.from_config(
                config,
                cache_path=args.cache_path,
                request_budget=args.model_request_budget,
            )
            evaluators.append(LanguageAndToneEvaluator(judge))
        results = run_evaluators(conversations, evaluators)
        summary = summarize_results(
            results,
            conversation_count=len(conversations),
            evaluator_ids=[evaluator.evaluator_id for evaluator in evaluators],
        )
        write_run_outputs(args.output_dir, results, summary)
    except InputFormatError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    except JudgeConfigurationError as exc:
        print(f"Model configuration error: {exc}", file=sys.stderr)
        return 2
    except FileExistsError as exc:
        print(f"Output error: {exc}", file=sys.stderr)
        return 2
    except OSError:
        print("Output error: unable to write the requested run files", file=sys.stderr)
        return 2

    print(f"Processed {len(conversations)} conversations; results written to {args.output_dir}")
    return 0
