"""Provider runners for OpenAI, Anthropic, Gemini, and built-in mock."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .pricing import estimate_cost_usd
from .validator import ValidationResult, validate_output


@dataclass
class TargetSpec:
    provider: str
    model: str
    temperature: float = 0.0

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model} (t={self.temperature})"


@dataclass
class RunResult:
    target: TargetSpec
    output: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    cost_usd: float
    validation: ValidationResult | None = None
    error: str | None = None


def parse_target(spec: str) -> TargetSpec:
    """Parse 'provider:model@temp' (temp optional, defaults to 0.0)."""
    temp = 0.0
    if "@" in spec:
        spec_part, temp_str = spec.rsplit("@", 1)
        temp = float(temp_str)
    else:
        spec_part = spec

    if ":" not in spec_part:
        raise ValueError(f"Target '{spec}' must be in 'provider:model[@temp]' format")
    provider, model = spec_part.split(":", 1)
    return TargetSpec(provider=provider.lower().strip(), model=model.strip(), temperature=temp)


def _post_json(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int = 60) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _run_openai(target: TargetSpec, prompt: str) -> tuple[str, int, int]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set")
    data = _post_json(
        "https://api.openai.com/v1/chat/completions",
        {"Authorization": f"Bearer {api_key}"},
        {
            "model": target.model,
            "temperature": target.temperature,
            "messages": [{"role": "user", "content": prompt}],
        },
    )
    text = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    return text, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))


def _run_anthropic(target: TargetSpec, prompt: str) -> tuple[str, int, int]:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    data = _post_json(
        "https://api.anthropic.com/v1/messages",
        {"x-api-key": api_key, "anthropic-version": "2023-06-01"},
        {
            "model": target.model,
            "max_tokens": 1024,
            "temperature": target.temperature,
            "messages": [{"role": "user", "content": prompt}],
        },
    )
    text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
    usage = data.get("usage", {})
    return text, int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))


def _run_gemini(target: TargetSpec, prompt: str) -> tuple[str, int, int]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{target.model}:generateContent?key={api_key}"
    data = _post_json(
        url,
        {},
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": target.temperature},
        },
    )
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    usage = data.get("usageMetadata", {})
    return text, int(usage.get("promptTokenCount", 0)), int(usage.get("candidatesTokenCount", 0))


def _run_mock(target: TargetSpec, prompt: str) -> tuple[str, int, int]:
    """Deterministic mock provider for offline testing and demos."""
    time.sleep(0.03 if "fast" in target.model else 0.08)
    in_tok = max(12, len(prompt.split()) * 2)
    if target.temperature >= 0.7:
        payload = {
            "summary": "Creative variant with higher temperature",
            "status": "ok",
            "score": 0.91,
            "tags": ["llm", "benchmark", "creative"],
        }
    else:
        payload = {
            "summary": "Deterministic baseline response",
            "status": "ok",
            "score": 0.95,
            "tags": ["llm", "benchmark"],
        }
    text = json.dumps(payload, indent=2)
    out_tok = len(text.split()) * 2
    return text, in_tok, out_tok


_PROVIDERS = {
    "openai": _run_openai,
    "anthropic": _run_anthropic,
    "gemini": _run_gemini,
    "mock": _run_mock,
}


def run_target(target: TargetSpec, prompt: str, schema: dict[str, Any] | None = None, check_json: bool = False) -> RunResult:
    """Execute prompt against target, measure latency/cost, and validate output."""
    runner = _PROVIDERS.get(target.provider)
    if runner is None:
        return RunResult(
            target=target,
            output="",
            latency_ms=0.0,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            error=f"Unsupported provider '{target.provider}'",
        )

    start = time.perf_counter()
    try:
        text, in_tok, out_tok = runner(target, prompt)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        cost = estimate_cost_usd(target.model, in_tok, out_tok)
        validation = validate_output(text, schema) if (check_json or schema is not None) else None
        return RunResult(
            target=target,
            output=text,
            latency_ms=elapsed_ms,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=cost,
            validation=validation,
        )
    except (urllib.error.URLError, KeyError, RuntimeError, ValueError) as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        return RunResult(
            target=target,
            output="",
            latency_ms=elapsed_ms,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
            error=str(exc),
        )
