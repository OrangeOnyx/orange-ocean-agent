"""
schema_validator.py
-------------------
Thin wrapper around jsonschema.validate that loads schemas by name from
the ``schemas/`` directory at the repo root.

Usage::

    from tool_runtime.py.schema_validator import validate
    validate(my_dict, "tool_call_envelope")   # raises jsonschema.ValidationError on failure
"""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

# Resolve schema directory relative to this file:
#   tool_runtime/py/schema_validator.py  →  ../../schemas/
_SCHEMA_DIR: Path = Path(__file__).resolve().parent.parent.parent / "schemas"

# Simple in-process cache — schemas don't change at runtime.
_cache: dict[str, dict] = {}


def _load_schema(name: str) -> dict:
    """Load and cache a schema by its base name (without .schema.json)."""
    if name not in _cache:
        path = _SCHEMA_DIR / f"{name}.schema.json"
        if not path.exists():
            raise FileNotFoundError(
                f"Schema file not found: {path}. "
                f"Available schemas: {[p.stem for p in _SCHEMA_DIR.glob('*.schema.json')]}"
            )
        _cache[name] = json.loads(path.read_text(encoding="utf-8"))
    return _cache[name]


def validate(instance: dict, schema_name: str) -> None:
    """
    Validate *instance* against the named schema.

    :param instance:    The Python dict to validate.
    :param schema_name: Base name of the schema file, e.g. ``"tool_call_envelope"``.
    :raises jsonschema.ValidationError: If the instance does not conform.
    :raises FileNotFoundError: If the schema file does not exist.
    """
    schema = _load_schema(schema_name)
    jsonschema.validate(instance, schema)


def clear_cache() -> None:
    """Clear the schema cache (useful in tests that modify schema files)."""
    _cache.clear()
