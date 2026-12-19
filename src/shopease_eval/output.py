"""Safe JSONL/JSON result writing for a single evaluator run."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from pathlib import Path

from .models import EvaluationResult


def write_run_outputs(
    output_dir: str | Path,
    results: Iterable[EvaluationResult],
    summary: dict,
) -> None:
    """Write results into a new or empty run directory; refuse to overwrite data."""

    destination = Path(output_dir)
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise FileExistsError(f"output directory is not empty: {destination}")
    destination.mkdir(parents=True, exist_ok=True)

    results_tmp = destination / ".results.jsonl.tmp"
    summary_tmp = destination / ".summary.json.tmp"
    try:
        with results_tmp.open("w", encoding="utf-8", newline="\n") as stream:
            for result in results:
                stream.write(json.dumps(result.to_dict(), ensure_ascii=False, sort_keys=True))
                stream.write("\n")
        with summary_tmp.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(summary, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(results_tmp, destination / "results.jsonl")
        os.replace(summary_tmp, destination / "summary.json")
    finally:
        results_tmp.unlink(missing_ok=True)
        summary_tmp.unlink(missing_ok=True)
