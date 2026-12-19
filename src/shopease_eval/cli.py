"""Command-line entry point for offline conversation evaluation."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .diagnostics import TraceIntegrityEvaluator
from .engine import run_evaluators, summarize_results
from .loader import InputFormatError, load_jsonl
from .output import write_run_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shopease-eval",
        description="Validate and run ShopEase conversation evaluators offline.",
    )
    parser.add_argument("--input", required=True, type=Path, help="UTF-8 JSONL conversation file")
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="new or empty directory for this run's results and summary",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        conversations = load_jsonl(args.input)
        evaluators = (TraceIntegrityEvaluator(),)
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
    except FileExistsError as exc:
        print(f"Output error: {exc}", file=sys.stderr)
        return 2
    except OSError:
        print("Output error: unable to write the requested run files", file=sys.stderr)
        return 2

    print(
        f"Processed {len(conversations)} conversations; "
        f"trace diagnostics written to {args.output_dir}"
    )
    return 0
