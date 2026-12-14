"""Lightweight JSON and JSON-Schema validator using only the Python stdlib."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

_TYPE_MAP: dict[str, tuple[type, ...]] = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "number": (int, float),
    "integer": (int,),
    "boolean": (bool,),
    "null": (type(None),),
}


@dataclass
class ValidationResult:
    valid: bool
    error: str | None = None


def _extract_json(text: str) -> str:
    """Strip optional markdown code fences around JSON."""
    stripped = text.strip()
    match = re.match(r"^```(?:json)?\s*\n(.*?)\n```$", stripped, re.DOTALL)
    return match.group(1).strip() if match else stripped


def _check_schema(data: Any, schema: dict[str, Any], path: str = "$") -> str | None:
    expected_type = schema.get("type")
    if expected_type:
        py_types = _TYPE_MAP.get(expected_type)
        if py_types:
            # In Python bool is a subclass of int; guard integer/number checks.
            if expected_type in ("integer", "number") and isinstance(data, bool):
                return f"{path}: expected {expected_type}, got boolean"
            if not isinstance(data, py_types):
                return f"{path}: expected {expected_type}, got {type(data).__name__}"

    if isinstance(data, dict):
        for req in schema.get("required", []):
            if req not in data:
                return f"{path}: missing required key '{req}'"
        props = schema.get("properties", {})
        for key, subschema in props.items():
            if key in data:
                err = _check_schema(data[key], subschema, f"{path}.{key}")
                if err:
                    return err

    if isinstance(data, list) and "items" in schema:
        for idx, item in enumerate(data):
            err = _check_schema(item, schema["items"], f"{path}[{idx}]")
            if err:
                return err

    return None


def validate_output(text: str, schema: dict[str, Any] | None = None) -> ValidationResult:
    """Validate that text is valid JSON and optionally conforms to schema."""
    raw = _extract_json(text)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        return ValidationResult(valid=False, error=f"Invalid JSON: {exc.msg} (line {exc.lineno})")

    if schema is not None:
        err = _check_schema(parsed, schema)
        if err:
            return ValidationResult(valid=False, error=err)

    return ValidationResult(valid=True)
