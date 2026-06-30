"""Loader interfaces."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class LoadedModel:
    path: Path
    source_format: str
    shape: Any
    kernel: str

