"""Unit tests for llm-bench-diff."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from llm_bench_diff.cli import main
from llm_bench_diff.pricing import estimate_cost_usd
from llm_bench_diff.runners import parse_target, run_target
from llm_bench_diff.validator import validate_output


class TestValidator(unittest.TestCase):
    def test_valid_json_and_schema(self) -> None:
        schema = {
            "type": "object",
            "required": ["summary", "score"],
            "properties": {
                "summary": {"type": "string"},
                "score": {"type": "number"},
            },
        }
        res = validate_output('```json\n{"summary": "ok", "score": 0.9}\n```', schema)
        self.assertTrue(res.valid)

    def test_missing_required_key(self) -> None:
        schema = {"type": "object", "required": ["summary", "score"]}
        res = validate_output('{"summary": "ok"}', schema)
        self.assertFalse(res.valid)
        self.assertIn("score", res.error or "")

    def test_invalid_json(self) -> None:
        res = validate_output("not json at all")
        self.assertFalse(res.valid)
        self.assertIn("Invalid JSON", res.error or "")


class TestRunnerAndCli(unittest.TestCase):
    def test_parse_target(self) -> None:
        t = parse_target("openai:gpt-4o@0.3")
        self.assertEqual(t.provider, "openai")
        self.assertEqual(t.model, "gpt-4o")
        self.assertAlmostEqual(t.temperature, 0.3)

    def test_pricing(self) -> None:
        cost = estimate_cost_usd("gpt-4o", 1_000_000, 1_000_000)
        self.assertAlmostEqual(cost, 12.50)

    def test_mock_cli_generates_html_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            out_html = tmp_path / "scorecard.html"
            out_json = tmp_path / "results.json"
            schema_file = tmp_path / "schema.json"
            schema_file.write_text(
                json.dumps({"type": "object", "required": ["summary", "status", "score"]}),
                encoding="utf-8",
            )
            rc = main(
                [
                    "--prompt",
                    "Return a JSON summary",
                    "--targets",
                    "mock:mock-fast@0.0,mock:mock-smart@0.7",
                    "--schema",
                    str(schema_file),
                    "--out",
                    str(out_html),
                    "--json-out",
                    str(out_json),
                ]
            )
            self.assertEqual(rc, 0)
            html_text = out_html.read_text(encoding="utf-8")
            self.assertIn("llm-bench-diff Scorecard", html_text)
            self.assertIn("SCHEMA PASS", html_text)
            self.assertIn("diff-add", html_text)
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(len(data), 2)


if __name__ == "__main__":
    unittest.main()
