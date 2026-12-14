"""CLI entrypoint for llm-bench-diff."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .report import generate_html_report
from .runners import parse_target, run_target


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="llm-bench-diff",
        description="Run a prompt across multiple LLM targets, validate JSON/schema, and generate an HTML diff scorecard.",
    )
    prompt_group = parser.add_mutually_exclusive_group(required=True)
    prompt_group.add_argument("--prompt", help="Prompt text to benchmark")
    prompt_group.add_argument("--prompt-file", type=Path, help="Path to a text file containing the prompt")
    parser.add_argument(
        "--targets",
        required=True,
        help="Comma-separated targets in 'provider:model[@temp]' format (e.g. mock:mock-fast@0.0,mock:mock-smart@0.7)",
    )
    parser.add_argument("--schema", type=Path, help="Optional JSON Schema file to validate outputs against")
    parser.add_argument("--json", action="store_true", dest="check_json", help="Validate that outputs are valid JSON")
    parser.add_argument("--out", type=Path, default=Path("report.html"), help="Output HTML report path (default: report.html)")
    parser.add_argument("--json-out", type=Path, help="Optional path to write raw results as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    prompt = args.prompt if args.prompt is not None else args.prompt_file.read_text(encoding="utf-8")

    schema = None
    if args.schema is not None:
        schema = json.loads(args.schema.read_text(encoding="utf-8"))

    targets = [parse_target(t.strip()) for t in args.targets.split(",") if t.strip()]
    if not targets:
        print("Error: at least one target is required", file=sys.stderr)
        return 2

    results = [run_target(t, prompt, schema=schema, check_json=args.check_json) for t in targets]

    html_doc = generate_html_report(prompt, results)
    args.out.write_text(html_doc, encoding="utf-8")
    print(f"Wrote HTML scorecard to {args.out}")

    if args.json_out is not None:
        args.json_out.write_text(json.dumps([asdict(r) for r in results], indent=2), encoding="utf-8")
        print(f"Wrote JSON results to {args.json_out}")

    for r in results:
        status = "ERR" if r.error else ("PASS" if (r.validation is None or r.validation.valid) else "FAIL")
        print(f"  {r.target.label:<35} {status:<5} {r.latency_ms:7.1f} ms  ${r.cost_usd:.6f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
