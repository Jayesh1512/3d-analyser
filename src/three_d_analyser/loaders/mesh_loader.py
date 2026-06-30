"""Dependency-light mesh loaders for OBJ, STL, PLY, and GLTF."""

from __future__ import annotations

import base64
import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

from three_d_analyser.exceptions import ModelLoadError
from three_d_analyser.loaders.base import LoadedModel


VectorTuple = Tuple[float, float, float]
FaceTuple = Tuple[int, ...]


@dataclass(frozen=True)
class MeshModel:
    vertices: List[VectorTuple]
    faces: List[FaceTuple]
    attributes: Dict[str, Any]


class MeshLoader:
    supported_suffixes = {".obj", ".stl", ".ply", ".gltf", ".glb"}

    def can_load(self, path: Path) -> bool:
        return path.suffix.lower() in self.supported_suffixes

    def load(self, path: Path) -> LoadedModel:
        if not path.exists():
            raise ModelLoadError(f"Input file does not exist: {path}")
        suffix = path.suffix.lower()
        if suffix == ".obj":
            mesh = _load_obj(path)
            source_format = "OBJ"
        elif suffix == ".stl":
            mesh = _load_stl(path)
            source_format = "STL"
        elif suffix == ".ply":
            mesh = _load_ply(path)
            source_format = "PLY"
        elif suffix == ".gltf":
            mesh = _load_gltf(path)
            source_format = "GLTF"
        elif suffix == ".glb":
            mesh = _load_glb(path)
            source_format = "GLB"
        else:
            raise ModelLoadError(f"Unsupported mesh file: {path}")

        return LoadedModel(
            path=path,
            source_format=source_format,
            shape=mesh,
            kernel="built-in mesh parser",
        )


def _load_obj(path: Path) -> MeshModel:
    vertices: List[VectorTuple] = []
    faces: List[FaceTuple] = []
    object_names: List[str] = []

    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if parts[0] == "v" and len(parts) >= 4:
            vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif parts[0] == "f" and len(parts) >= 4:
            indices = [_parse_obj_index(token, len(vertices), line_number) for token in parts[1:]]
            faces.append(tuple(indices))
        elif parts[0] in {"o", "g"} and len(parts) > 1:
            object_names.append(" ".join(parts[1:]))

    _validate_mesh(vertices, faces, path)
    return MeshModel(vertices, faces, {"object_names": object_names})


def _parse_obj_index(token: str, vertex_count: int, line_number: int) -> int:
    raw_index = token.split("/")[0]
    if not raw_index:
        raise ModelLoadError(f"OBJ face is missing a vertex index at line {line_number}")
    index = int(raw_index)
    if index < 0:
        resolved = vertex_count + index
    else:
        resolved = index - 1
    if resolved < 0 or resolved >= vertex_count:
        raise ModelLoadError(f"OBJ vertex index out of range at line {line_number}: {token}")
    return resolved


def _load_stl(path: Path) -> MeshModel:
    data = path.read_bytes()
    if _looks_like_binary_stl(data):
        return _load_binary_stl(data, path)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return _load_binary_stl(data, path)
    return _load_ascii_stl(text, path)


def _looks_like_binary_stl(data: bytes) -> bool:
    if len(data) < 84:
        return False
    triangle_count = struct.unpack("<I", data[80:84])[0]
    return len(data) == 84 + triangle_count * 50


def _load_binary_stl(data: bytes, path: Path) -> MeshModel:
    if len(data) < 84:
        raise ModelLoadError(f"Binary STL is too small: {path}")
    triangle_count = struct.unpack("<I", data[80:84])[0]
    expected_size = 84 + triangle_count * 50
    if len(data) < expected_size:
        raise ModelLoadError(f"Binary STL is truncated: {path}")

    vertices: List[VectorTuple] = []
    faces: List[FaceTuple] = []
    vertex_ids: Dict[VectorTuple, int] = {}
    offset = 84
    for _ in range(triangle_count):
        offset += 12
        face_indices: List[int] = []
        for _vertex_index in range(3):
            vertex = struct.unpack("<fff", data[offset : offset + 12])
            offset += 12
            face_indices.append(_dedupe_vertex(vertex, vertices, vertex_ids))
        faces.append(tuple(face_indices))
        offset += 2

    _validate_mesh(vertices, faces, path)
    return MeshModel(vertices, faces, {"stl_encoding": "binary"})


def _load_ascii_stl(text: str, path: Path) -> MeshModel:
    vertices: List[VectorTuple] = []
    faces: List[FaceTuple] = []
    vertex_ids: Dict[VectorTuple, int] = {}
    current_face: List[int] = []

    for raw_line in text.splitlines():
        parts = raw_line.strip().split()
        if len(parts) == 4 and parts[0].lower() == "vertex":
            vertex = (float(parts[1]), float(parts[2]), float(parts[3]))
            current_face.append(_dedupe_vertex(vertex, vertices, vertex_ids))
            if len(current_face) == 3:
                faces.append(tuple(current_face))
                current_face = []

    _validate_mesh(vertices, faces, path)
    return MeshModel(vertices, faces, {"stl_encoding": "ascii"})


def _load_ply(path: Path) -> MeshModel:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "ply":
        raise ModelLoadError(f"Not a PLY file: {path}")

    vertex_count = 0
    face_count = 0
    format_name = None
    header_end = None
    for index, raw_line in enumerate(lines):
        parts = raw_line.strip().split()
        if not parts:
            continue
        if parts[0] == "format":
            format_name = parts[1]
        elif parts[:2] == ["element", "vertex"]:
            vertex_count = int(parts[2])
        elif parts[:2] == ["element", "face"]:
            face_count = int(parts[2])
        elif parts[0] == "end_header":
            header_end = index + 1
            break

    if format_name != "ascii":
        raise ModelLoadError("Only ASCII PLY is supported by the built-in loader")
    if header_end is None:
        raise ModelLoadError(f"PLY header is missing end_header: {path}")

    body = lines[header_end:]
    if len(body) < vertex_count + face_count:
        raise ModelLoadError(f"PLY body is shorter than declared counts: {path}")

    vertices = []
    for raw_line in body[:vertex_count]:
        parts = raw_line.strip().split()
        vertices.append((float(parts[0]), float(parts[1]), float(parts[2])))

    faces = []
    for raw_line in body[vertex_count : vertex_count + face_count]:
        parts = raw_line.strip().split()
        vertex_total = int(parts[0])
        indices = tuple(int(value) for value in parts[1 : 1 + vertex_total])
        faces.append(indices)

    _validate_mesh(vertices, faces, path)
    return MeshModel(vertices, faces, {})


def _load_gltf(path: Path) -> MeshModel:
    data = json.loads(path.read_text(encoding="utf-8"))
    return _load_gltf_data(data, path)


def _load_glb(path: Path) -> MeshModel:
    data = path.read_bytes()
    if len(data) < 12:
        raise ModelLoadError(f"GLB is too small: {path}")
    magic, version, _length = struct.unpack("<III", data[:12])
    if magic != 0x46546C67 or version != 2:
        raise ModelLoadError(f"Only GLB version 2 is supported: {path}")

    offset = 12
    json_chunk = None
    binary_chunk = None
    while offset + 8 <= len(data):
        chunk_length, chunk_type = struct.unpack("<II", data[offset : offset + 8])
        offset += 8
        chunk = data[offset : offset + chunk_length]
        offset += chunk_length
        if chunk_type == 0x4E4F534A:
            json_chunk = chunk
        elif chunk_type == 0x004E4942:
            binary_chunk = chunk

    if json_chunk is None:
        raise ModelLoadError(f"GLB JSON chunk is missing: {path}")
    gltf = json.loads(json_chunk.decode("utf-8"))
    return _load_gltf_data(gltf, path, binary_chunk)


def _load_gltf_data(
    data: Dict[str, Any],
    path: Path,
    glb_binary: bytes = None,
) -> MeshModel:
    buffers = [
        _load_gltf_buffer(path, buffer, glb_binary, index)
        for index, buffer in enumerate(data.get("buffers", []))
    ]
    buffer_views = data.get("bufferViews", [])
    accessors = data.get("accessors", [])

    vertices: List[VectorTuple] = []
    faces: List[FaceTuple] = []

    for mesh in data.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            if primitive.get("mode", 4) != 4:
                continue
            position_accessor = primitive.get("attributes", {}).get("POSITION")
            if position_accessor is None:
                continue
            primitive_vertices = _read_gltf_accessor(
                accessors[position_accessor], buffer_views, buffers
            )
            index_offset = len(vertices)
            vertices.extend(tuple(row) for row in primitive_vertices)

            if "indices" in primitive:
                indices = [
                    int(row[0])
                    for row in _read_gltf_accessor(
                        accessors[primitive["indices"]], buffer_views, buffers
                    )
                ]
            else:
                indices = list(range(len(primitive_vertices)))

            for index in range(0, len(indices), 3):
                triangle = indices[index : index + 3]
                if len(triangle) == 3:
                    faces.append(tuple(index_offset + item for item in triangle))

    _validate_mesh(vertices, faces, path)
    return MeshModel(vertices, faces, {"mesh_count": len(data.get("meshes", []))})


def _load_gltf_buffer(
    path: Path,
    buffer: Dict[str, Any],
    glb_binary: bytes,
    index: int,
) -> bytes:
    uri = buffer.get("uri")
    if not uri and glb_binary is not None and index == 0:
        return glb_binary
    if not uri:
        raise ModelLoadError("GLTF buffers without a URI are not supported")
    if uri.startswith("data:"):
        _, encoded = uri.split(",", 1)
        return base64.b64decode(encoded)
    buffer_path = path.parent / uri
    return buffer_path.read_bytes()


def _read_gltf_accessor(
    accessor: Dict[str, Any],
    buffer_views: Sequence[Dict[str, Any]],
    buffers: Sequence[bytes],
) -> List[Tuple[float, ...]]:
    view = buffer_views[accessor["bufferView"]]
    buffer = buffers[view["buffer"]]
    component_type = accessor["componentType"]
    accessor_type = accessor["type"]
    count = accessor["count"]

    component_format, component_size = _gltf_component_format(component_type)
    component_total = _gltf_component_count(accessor_type)
    stride = view.get("byteStride", component_size * component_total)
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    row_format = "<" + component_format * component_total

    values = []
    for row_index in range(count):
        start = offset + row_index * stride
        row = struct.unpack(row_format, buffer[start : start + component_size * component_total])
        values.append(tuple(float(item) for item in row))
    return values


def _gltf_component_format(component_type: int) -> Tuple[str, int]:
    formats = {
        5120: ("b", 1),
        5121: ("B", 1),
        5122: ("h", 2),
        5123: ("H", 2),
        5125: ("I", 4),
        5126: ("f", 4),
    }
    if component_type not in formats:
        raise ModelLoadError(f"Unsupported GLTF component type: {component_type}")
    return formats[component_type]


def _gltf_component_count(accessor_type: str) -> int:
    counts = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    if accessor_type not in counts:
        raise ModelLoadError(f"Unsupported GLTF accessor type: {accessor_type}")
    return counts[accessor_type]


def _dedupe_vertex(
    vertex: Iterable[float],
    vertices: List[VectorTuple],
    vertex_ids: Dict[VectorTuple, int],
) -> int:
    normalized = tuple(round(float(value), 9) for value in vertex)
    if normalized not in vertex_ids:
        vertex_ids[normalized] = len(vertices)
        vertices.append(normalized)
    return vertex_ids[normalized]


def _validate_mesh(vertices: Sequence[VectorTuple], faces: Sequence[FaceTuple], path: Path) -> None:
    if not vertices:
        raise ModelLoadError(f"Mesh has no vertices: {path}")
    if not faces:
        raise ModelLoadError(f"Mesh has no faces: {path}")
    for face in faces:
        if len(face) < 3:
            raise ModelLoadError(f"Mesh contains a face with fewer than 3 vertices: {path}")
        for index in face:
            if index < 0 or index >= len(vertices):
                raise ModelLoadError(f"Mesh face references vertex {index} outside range: {path}")
