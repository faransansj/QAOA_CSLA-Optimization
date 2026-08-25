"""Canonical serialization and semantic hashing."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any

from .errors import InvalidModelError


def canonical_float(value: float) -> str:
    """Return a platform-stable finite-float representation."""
    if not math.isfinite(value):
        raise InvalidModelError("NaN and infinity are not valid semantic data")
    return (0.0 if value == 0.0 else value).hex()


def canonicalize(value: Any) -> Any:
    """Convert supported values into a deterministic JSON-compatible tree."""
    if is_dataclass(value) and not isinstance(value, type):
        return canonicalize(asdict(value))
    if isinstance(value, Enum):
        return canonicalize(value.value)
    if isinstance(value, float):
        return {"$float": canonical_float(value)}
    if isinstance(value, Mapping):
        keys = tuple(str(key) for key in value)
        if len(set(keys)) != len(keys):
            raise InvalidModelError("canonical mapping keys collide after string conversion")
        return {str(key): canonicalize(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, tuple | list):
        return [canonicalize(item) for item in value]
    if value is None or isinstance(value, str | int | bool):
        return value
    raise TypeError(f"unsupported canonical value: {type(value).__name__}")


def canonical_json_bytes(value: Any) -> bytes:
    """Serialize semantic content without timestamps, paths, or insertion order."""
    return json.dumps(
        canonicalize(value), sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")


def semantic_hash(value: Any) -> str:
    """Return a SHA-256 digest of canonical semantic content."""
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()
