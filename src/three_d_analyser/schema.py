"""Document schema for deterministic 3D model analysis output."""

from __future__ import annotations

from dataclasses import dataclass, field, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


JsonDict = Dict[str, Any]


@dataclass(frozen=True)
class Vector3:
    x: float
    y: float
    z: float


@dataclass(frozen=True)
class BoundingBox:
    min: Vector3
    max: Vector3


@dataclass
class Metadata:
    source_file: str
    source_format: str
    analyser_version: str = "0.1.0"
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    units: Optional[str] = None
    kernel: Optional[str] = None


@dataclass
class Entity:
    id: str
    type: str
    geometry: JsonDict = field(default_factory=dict)
    parameters: JsonDict = field(default_factory=dict)
    relationships: JsonDict = field(default_factory=dict)
    measurements: JsonDict = field(default_factory=dict)


@dataclass
class ModelDocument:
    metadata: Metadata
    geometry: JsonDict = field(default_factory=dict)
    topology: JsonDict = field(default_factory=dict)
    entities: JsonDict = field(default_factory=dict)
    relationships: JsonDict = field(default_factory=dict)
    measurements: JsonDict = field(default_factory=dict)
    manufacturing: JsonDict = field(default_factory=dict)
    quality: JsonDict = field(default_factory=dict)

    def to_dict(self) -> JsonDict:
        return to_plain_data(self)


class EntityIdFactory:
    """Generates deterministic IDs during one traversal pass."""

    def __init__(self) -> None:
        self._counters: Dict[str, int] = {}

    def next(self, prefix: str) -> str:
        count = self._counters.get(prefix, 0) + 1
        self._counters[prefix] = count
        return f"{prefix}_{count:04d}"


def make_empty_document(source_file: Path, source_format: str) -> ModelDocument:
    return ModelDocument(
        metadata=Metadata(
            source_file=str(source_file),
            source_format=source_format,
        ),
        entities={
            "bodies": [],
            "shells": [],
            "faces": [],
            "loops": [],
            "edges": [],
            "vertices": [],
            "features": [],
        },
        manufacturing={
            "sheet_thickness": None,
            "bend_sequence": [],
            "draft_angles": [],
            "minimum_wall_thickness": None,
            "hole_spacing": [],
            "tool_accessibility": [],
            "feature_accessibility": [],
            "process_hints": [],
        },
        quality={
            "self_intersections": [],
            "duplicate_geometry": [],
            "invalid_faces": [],
            "degenerate_edges": [],
            "non_manifold_geometry": [],
            "open_boundaries": [],
            "small_feature_warnings": [],
        },
    )


def to_plain_data(value: Any) -> Any:
    if is_dataclass(value):
        return {
            key: to_plain_data(item)
            for key, item in value.__dict__.items()
            if item is not None
        }
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): to_plain_data(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain_data(item) for item in value]
    return value


def vector_to_dict(vector: Optional[Vector3]) -> Optional[JsonDict]:
    if vector is None:
        return None
    return to_plain_data(vector)

