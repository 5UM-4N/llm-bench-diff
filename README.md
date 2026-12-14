# llm-bench-diff

A zero-dependency Python CLI + standalone HTML report generator that runs a prompt across multiple LLM models/temperatures, validates JSON/schema output, and produces a side-by-side visual diff, latency, and token-cost scorecard.

## Quickstart

```bash
pip install -e .
```

Try it immediately offline with the built-in `mock` provider:

```bash
llm-bench-diff \
  --prompt "Summarize this repo in JSON" \
  --targets "mock:mock-fast@0.0,mock:mock-smart@0.7" \
  --json \
  --out report.html
```

## Real Providers

Set the API key for the provider(s) you want to compare:

- `OPENAI_API_KEY` for `openai:<model>` (e.g. `openai:gpt-4o@0.0`, `openai:gpt-4o-mini@0.2`)
- `ANTHROPIC_API_KEY` for `anthropic:<model>` (e.g. `anthropic:claude-3-5-sonnet-latest@0.0`)
- `GEMINI_API_KEY` for `gemini:<model>` (e.g. `gemini:gemini-2.5-flash@0.0`)

Example with JSON Schema validation:

```bash
llm-bench-diff \
  --prompt-file prompt.txt \
  --targets "openai:gpt-4o-mini@0.0,anthropic:claude-3-5-haiku-latest@0.0,gemini:gemini-2.5-flash@0.0" \
  --schema schema.json \
  --out scorecard.html
```
