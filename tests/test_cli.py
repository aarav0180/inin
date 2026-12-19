"""Focused tests for CLI output and overwrite/error behavior."""

import json
from hashlib import sha256

from shopease_eval.cli import main

from .helpers import simple_record, write_jsonl


def test_cli_writes_trace_results_and_summary_without_changing_input(tmp_path) -> None:
    source = tmp_path / "input.jsonl"
    output_dir = tmp_path / "outputs" / "run-01"
    write_jsonl(source, simple_record())
    before_digest = sha256(source.read_bytes()).hexdigest()

    exit_code = main(["--input", str(source), "--output-dir", str(output_dir)])

    assert exit_code == 0
    result_lines = (output_dir / "results.jsonl").read_text(encoding="utf-8").splitlines()
    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert len(result_lines) == 10
    assert json.loads(result_lines[0])["evaluator_id"] == "trace_integrity"
    assert summary["conversation_count"] == 1
    assert summary["evaluator_count"] == 10
    assert sha256(source.read_bytes()).hexdigest() == before_digest


def test_cli_refuses_to_overwrite_nonempty_run_directory(tmp_path, capsys) -> None:
    source = tmp_path / "input.jsonl"
    output_dir = tmp_path / "outputs"
    output_dir.mkdir()
    (output_dir / "keep.txt").write_text("do not overwrite", encoding="utf-8")
    write_jsonl(source, simple_record())

    exit_code = main(["--input", str(source), "--output-dir", str(output_dir)])

    assert exit_code == 2
    assert "not empty" in capsys.readouterr().err
    assert (output_dir / "keep.txt").read_text(encoding="utf-8") == "do not overwrite"


def test_cli_reports_invalid_input_and_does_not_create_results(tmp_path, capsys) -> None:
    source = tmp_path / "bad.jsonl"
    output_dir = tmp_path / "outputs"
    source.write_text("not-json\n", encoding="utf-8")

    exit_code = main(["--input", str(source), "--output-dir", str(output_dir)])

    assert exit_code == 2
    assert "Input error" in capsys.readouterr().err
    assert not output_dir.exists()
