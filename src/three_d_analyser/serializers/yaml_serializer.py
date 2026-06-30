"""Small deterministic YAML serializer for JSON-compatible data."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, List


def dump_yaml(data: Any) -> str:
    lines = list(_render_value(data, indent=0))
    return "\n".join(lines) + "\n"


def write_yaml(data: Any, output_path: Path) -> None:
    output_path.write_text(dump_yaml(data), encoding="utf-8")


def _render_value(value: Any, indent: int) -> Iterable[str]:
    prefix = " " * indent
    if isinstance(value, dict):
        if not value:
            yield f"{prefix}{{}}"
            return
        for key, item in value.items():
            safe_key = _format_key(str(key))
            if _is_scalar(item):
                yield f"{prefix}{safe_key}: {_format_scalar(item)}"
            elif isinstance(item, dict) and not item:
                yield f"{prefix}{safe_key}: {{}}"
            elif isinstance(item, list) and not item:
                yield f"{prefix}{safe_key}: []"
            else:
                yield f"{prefix}{safe_key}:"
                yield from _render_value(item, indent + 2)
        return

    if isinstance(value, list):
        if not value:
            yield f"{prefix}[]"
            return
        for item in value:
            if _is_scalar(item):
                yield f"{prefix}- {_format_scalar(item)}"
            else:
                rendered = list(_render_value(item, indent + 2))
                if rendered:
                    first = rendered[0].lstrip()
                    yield f"{prefix}- {first}"
                    for line in rendered[1:]:
                        yield line
                else:
                    yield f"{prefix}- null"
        return

    yield f"{prefix}{_format_scalar(value)}"


def _is_scalar(value: Any) -> bool:
    return value is None or isinstance(value, (str, int, float, bool))


def _format_key(value: str) -> str:
    if value.replace("_", "").replace("-", "").isalnum():
        return value
    return _quote(value)


def _format_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, (int, float)):
        return str(value)
    if value == "":
        return '""'
    if _needs_quotes(value):
        return _quote(value)
    return value


def _needs_quotes(value: str) -> bool:
    special_prefixes = ("-", "?", ":", "@", "`", "#", "!", "&", "*", "{", "}", "[", "]")
    return (
        value.startswith(special_prefixes)
        or value.strip() != value
        or ": " in value
        or "\n" in value
        or value.lower() in {"null", "true", "false", "yes", "no"}
    )


def _quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'
