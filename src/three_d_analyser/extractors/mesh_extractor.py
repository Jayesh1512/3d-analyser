"""Mesh extraction for OBJ, STL, PLY, and GLTF models."""

from __future__ import annotations

import math
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, DefaultDict, Dict, Iterable, List, Sequence, Set, Tuple

from three_d_analyser.loaders.base import LoadedModel
from three_d_analyser.loaders.mesh_loader import FaceTuple, MeshModel, VectorTuple
from three_d_analyser.schema import EntityIdFactory, ModelDocument, make_empty_document


EdgeKey = Tuple[int, int]
Triangle = Tuple[int, int, int]


class MeshExtractor:
    """Builds deterministic geometry/topology YAML from polygon mesh data."""

    def __init__(self, loaded_model: LoadedModel) -> None:
        self.loaded_model = loaded_model
        self.mesh: MeshModel = loaded_model.shape
        self.ids = EntityIdFactory()

    def extract(self) -> ModelDocument:
        document = make_empty_document(Path(self.loaded_model.path), self.loaded_model.source_format)
        document.metadata.kernel = self.loaded_model.kernel

        triangles = list(_triangulate_faces(self.mesh.faces))
        edge_to_faces = _edge_to_faces(self.mesh.faces)
        face_adjacency = _face_adjacency(edge_to_faces)
        vertex_to_faces = _vertex_to_faces(self.mesh.faces)
        vertex_to_edges = _vertex_to_edges(edge_to_faces)
        edge_ids = {edge: self.ids.next("edge") for edge in sorted(edge_to_faces)}
        face_ids = [self.ids.next("face") for _ in self.mesh.faces]
        vertex_ids = [self.ids.next("vertex") for _ in self.mesh.vertices]
        body_id = self.ids.next("body")
        shell_id = self.ids.next("shell")

        bounding_box = _bounding_box(self.mesh.vertices)
        surface_area = sum(_triangle_area(self.mesh.vertices, triangle) for triangle in triangles)
        signed_volume = sum(_triangle_signed_volume(self.mesh.vertices, triangle) for triangle in triangles)
        open_edges = sorted(edge for edge, faces in edge_to_faces.items() if len(faces) == 1)
        non_manifold_edges = sorted(edge for edge, faces in edge_to_faces.items() if len(faces) > 2)
        degenerate_faces = [
            face_ids[index]
            for index, face in enumerate(self.mesh.faces)
            if _polygon_area(self.mesh.vertices, face) <= 1e-12
        ]
        duplicate_faces = _duplicate_faces(self.mesh.faces, face_ids)
        connected_components = _connected_face_components(face_adjacency, len(self.mesh.faces))
        euler_characteristic = len(self.mesh.vertices) - len(edge_to_faces) + len(self.mesh.faces)

        document.geometry = {
            "bounding_box": bounding_box,
            "convex_hull": None,
            "oriented_bounding_box": None,
            "surface_area": surface_area,
            "volume": abs(signed_volume),
            "principal_axes": [],
            "inertia_tensor": [],
            "center_of_mass": _mesh_centroid(self.mesh.vertices),
            "maximum_extents": _maximum_extents(bounding_box),
            "minimum_extents": _minimum_extents(bounding_box),
        }

        document.entities = {
            "bodies": [
                {
                    "id": body_id,
                    "type": "mesh_body",
                    "geometry": {
                        "source_format": self.loaded_model.source_format,
                        "bounding_box": bounding_box,
                    },
                    "parameters": self.mesh.attributes,
                    "relationships": {"shells": [shell_id]},
                    "measurements": {
                        "surface_area": surface_area,
                        "volume": abs(signed_volume),
                        "face_count": len(self.mesh.faces),
                        "edge_count": len(edge_to_faces),
                        "vertex_count": len(self.mesh.vertices),
                    },
                }
            ],
            "shells": [
                {
                    "id": shell_id,
                    "type": "mesh_shell",
                    "geometry": {"closed": not open_edges},
                    "parameters": {},
                    "relationships": {"parent_body": body_id, "faces": face_ids},
                    "measurements": {
                        "face_count": len(self.mesh.faces),
                        "loop_count": len(self.mesh.faces),
                    },
                }
            ],
            "faces": _face_entities(
                self.mesh.vertices,
                self.mesh.faces,
                face_ids,
                vertex_ids,
                edge_ids,
                face_adjacency,
                body_id,
            ),
            "loops": _loop_entities(self.mesh.faces, face_ids, edge_ids),
            "edges": _edge_entities(self.mesh.vertices, edge_to_faces, edge_ids, face_ids, vertex_ids),
            "vertices": _vertex_entities(
                self.mesh.vertices,
                vertex_ids,
                edge_ids,
                face_ids,
                vertex_to_edges,
                vertex_to_faces,
            ),
            "features": [],
        }

        document.relationships = {
            "adjacency": {
                face_ids[index]: [face_ids[item] for item in sorted(neighbours)]
                for index, neighbours in face_adjacency.items()
            },
            "boundary_edges": [edge_ids[edge] for edge in open_edges],
            "non_manifold_edges": [edge_ids[edge] for edge in non_manifold_edges],
        }
        document.topology = {
            "body_count": 1,
            "shell_count": 1,
            "face_count": len(self.mesh.faces),
            "loop_count": len(self.mesh.faces),
            "edge_count": len(edge_to_faces),
            "vertex_count": len(self.mesh.vertices),
            "connected_components": len(connected_components),
            "euler_characteristic": euler_characteristic,
            "genus": _genus(euler_characteristic, open_edges, connected_components),
            "boundary_components": _boundary_component_count(open_edges),
            "open_edges": [edge_ids[edge] for edge in open_edges],
            "non_manifold_edges": [edge_ids[edge] for edge in non_manifold_edges],
        }
        document.measurements = {
            "global": {
                "surface_area": surface_area,
                "volume": abs(signed_volume),
                "center_of_mass": document.geometry["center_of_mass"],
                "bounding_box": bounding_box,
            }
        }
        document.quality.update(
            {
                "duplicate_geometry": duplicate_faces,
                "degenerate_edges": _degenerate_edges(self.mesh.vertices, edge_to_faces, edge_ids),
                "invalid_faces": degenerate_faces,
                "non_manifold_geometry": [edge_ids[edge] for edge in non_manifold_edges],
                "open_boundaries": [edge_ids[edge] for edge in open_edges],
            }
        )
        return document


def _face_entities(
    vertices: Sequence[VectorTuple],
    faces: Sequence[FaceTuple],
    face_ids: Sequence[str],
    vertex_ids: Sequence[str],
    edge_ids: Dict[EdgeKey, str],
    face_adjacency: Dict[int, Set[int]],
    body_id: str,
) -> List[Dict[str, Any]]:
    entities = []
    for index, face in enumerate(faces):
        edges = [_edge_key(face[item], face[(item + 1) % len(face)]) for item in range(len(face))]
        entities.append(
            {
                "id": face_ids[index],
                "type": "mesh_polygon",
                "geometry": {
                    "polygon_vertex_count": len(face),
                    "normal": _polygon_normal(vertices, face),
                    "centroid": _face_centroid(vertices, face),
                    "vertices": [vertex_ids[item] for item in face],
                    "edges": [edge_ids[edge] for edge in edges],
                },
                "parameters": {},
                "relationships": {
                    "parent_body": body_id,
                    "adjacent_faces": [
                        face_ids[item] for item in sorted(face_adjacency.get(index, set()))
                    ],
                },
                "measurements": {"area": _polygon_area(vertices, face)},
            }
        )
    return entities


def _loop_entities(
    faces: Sequence[FaceTuple],
    face_ids: Sequence[str],
    edge_ids: Dict[EdgeKey, str],
) -> List[Dict[str, Any]]:
    entities = []
    loop_id_factory = EntityIdFactory()
    for index, face in enumerate(faces):
        edges = [_edge_key(face[item], face[(item + 1) % len(face)]) for item in range(len(face))]
        entities.append(
            {
                "id": loop_id_factory.next("loop"),
                "type": "outer",
                "edge_ids": [edge_ids[edge] for edge in edges],
                "face": face_ids[index],
                "closed": True,
            }
        )
    return entities


def _edge_entities(
    vertices: Sequence[VectorTuple],
    edge_to_faces: Dict[EdgeKey, List[int]],
    edge_ids: Dict[EdgeKey, str],
    face_ids: Sequence[str],
    vertex_ids: Sequence[str],
) -> List[Dict[str, Any]]:
    entities = []
    for edge in sorted(edge_to_faces):
        start, end = edge
        entities.append(
            {
                "id": edge_ids[edge],
                "type": "mesh_segment",
                "geometry": {
                    "curve": "line",
                    "start_vertex": vertex_ids[start],
                    "end_vertex": vertex_ids[end],
                },
                "parameters": {},
                "relationships": {
                    "adjacent_faces": [face_ids[index] for index in edge_to_faces[edge]]
                },
                "measurements": {"length": _distance(vertices[start], vertices[end])},
            }
        )
    return entities


def _vertex_entities(
    vertices: Sequence[VectorTuple],
    vertex_ids: Sequence[str],
    edge_ids: Dict[EdgeKey, str],
    face_ids: Sequence[str],
    vertex_to_edges: Dict[int, Set[EdgeKey]],
    vertex_to_faces: Dict[int, Set[int]],
) -> List[Dict[str, Any]]:
    entities = []
    for index, vertex in enumerate(vertices):
        entities.append(
            {
                "id": vertex_ids[index],
                "type": "mesh_vertex",
                "geometry": {"position": _vector_dict(vertex)},
                "parameters": {},
                "relationships": {
                    "connected_edges": [
                        edge_ids[edge] for edge in sorted(vertex_to_edges.get(index, set()))
                    ],
                    "connected_faces": [
                        face_ids[item] for item in sorted(vertex_to_faces.get(index, set()))
                    ],
                },
                "measurements": {"position": _vector_dict(vertex)},
            }
        )
    return entities


def _triangulate_faces(faces: Sequence[FaceTuple]) -> Iterable[Triangle]:
    for face in faces:
        for index in range(1, len(face) - 1):
            yield (face[0], face[index], face[index + 1])


def _edge_to_faces(faces: Sequence[FaceTuple]) -> Dict[EdgeKey, List[int]]:
    mapping: DefaultDict[EdgeKey, List[int]] = defaultdict(list)
    for face_index, face in enumerate(faces):
        for index in range(len(face)):
            mapping[_edge_key(face[index], face[(index + 1) % len(face)])].append(face_index)
    return dict(mapping)


def _edge_key(start: int, end: int) -> EdgeKey:
    return (start, end) if start < end else (end, start)


def _face_adjacency(edge_to_faces: Dict[EdgeKey, List[int]]) -> Dict[int, Set[int]]:
    adjacency: DefaultDict[int, Set[int]] = defaultdict(set)
    for faces in edge_to_faces.values():
        if len(faces) < 2:
            continue
        for face in faces:
            adjacency[face].update(other for other in faces if other != face)
    return dict(adjacency)


def _vertex_to_faces(faces: Sequence[FaceTuple]) -> Dict[int, Set[int]]:
    mapping: DefaultDict[int, Set[int]] = defaultdict(set)
    for face_index, face in enumerate(faces):
        for vertex_index in face:
            mapping[vertex_index].add(face_index)
    return dict(mapping)


def _vertex_to_edges(edge_to_faces: Dict[EdgeKey, List[int]]) -> Dict[int, Set[EdgeKey]]:
    mapping: DefaultDict[int, Set[EdgeKey]] = defaultdict(set)
    for edge in edge_to_faces:
        mapping[edge[0]].add(edge)
        mapping[edge[1]].add(edge)
    return dict(mapping)


def _bounding_box(vertices: Sequence[VectorTuple]) -> Dict[str, Any]:
    xs = [vertex[0] for vertex in vertices]
    ys = [vertex[1] for vertex in vertices]
    zs = [vertex[2] for vertex in vertices]
    return {
        "min": {"x": min(xs), "y": min(ys), "z": min(zs)},
        "max": {"x": max(xs), "y": max(ys), "z": max(zs)},
    }


def _maximum_extents(bounding_box: Dict[str, Any]) -> Dict[str, float]:
    return {
        axis: bounding_box["max"][axis] - bounding_box["min"][axis]
        for axis in ("x", "y", "z")
    }


def _minimum_extents(bounding_box: Dict[str, Any]) -> float:
    extents = _maximum_extents(bounding_box)
    return min(extents.values())


def _mesh_centroid(vertices: Sequence[VectorTuple]) -> Dict[str, float]:
    total = len(vertices)
    return {
        "x": sum(vertex[0] for vertex in vertices) / total,
        "y": sum(vertex[1] for vertex in vertices) / total,
        "z": sum(vertex[2] for vertex in vertices) / total,
    }


def _face_centroid(vertices: Sequence[VectorTuple], face: FaceTuple) -> Dict[str, float]:
    total = len(face)
    return {
        "x": sum(vertices[index][0] for index in face) / total,
        "y": sum(vertices[index][1] for index in face) / total,
        "z": sum(vertices[index][2] for index in face) / total,
    }


def _polygon_normal(vertices: Sequence[VectorTuple], face: FaceTuple) -> Dict[str, float]:
    normal = [0.0, 0.0, 0.0]
    for index, vertex_index in enumerate(face):
        current = vertices[vertex_index]
        following = vertices[face[(index + 1) % len(face)]]
        normal[0] += (current[1] - following[1]) * (current[2] + following[2])
        normal[1] += (current[2] - following[2]) * (current[0] + following[0])
        normal[2] += (current[0] - following[0]) * (current[1] + following[1])
    length = math.sqrt(sum(value * value for value in normal))
    if length == 0:
        return {"x": 0.0, "y": 0.0, "z": 0.0}
    return {"x": normal[0] / length, "y": normal[1] / length, "z": normal[2] / length}


def _polygon_area(vertices: Sequence[VectorTuple], face: FaceTuple) -> float:
    return sum(_triangle_area(vertices, triangle) for triangle in _triangulate_faces([face]))


def _triangle_area(vertices: Sequence[VectorTuple], triangle: Triangle) -> float:
    a, b, c = [vertices[index] for index in triangle]
    ab = _subtract(b, a)
    ac = _subtract(c, a)
    return 0.5 * _length(_cross(ab, ac))


def _triangle_signed_volume(vertices: Sequence[VectorTuple], triangle: Triangle) -> float:
    a, b, c = [vertices[index] for index in triangle]
    return _dot(a, _cross(b, c)) / 6.0


def _connected_face_components(
    face_adjacency: Dict[int, Set[int]],
    face_count: int,
) -> List[Set[int]]:
    unvisited = set(range(face_count))
    components = []
    while unvisited:
        start = unvisited.pop()
        component = {start}
        queue = deque([start])
        while queue:
            face = queue.popleft()
            for neighbour in face_adjacency.get(face, set()):
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    component.add(neighbour)
                    queue.append(neighbour)
        components.append(component)
    return components


def _boundary_component_count(open_edges: Sequence[EdgeKey]) -> int:
    if not open_edges:
        return 0
    adjacency: DefaultDict[int, Set[int]] = defaultdict(set)
    for start, end in open_edges:
        adjacency[start].add(end)
        adjacency[end].add(start)
    unvisited = set(adjacency)
    count = 0
    while unvisited:
        count += 1
        start = unvisited.pop()
        queue = deque([start])
        while queue:
            vertex = queue.popleft()
            for neighbour in adjacency[vertex]:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    queue.append(neighbour)
    return count


def _genus(
    euler_characteristic: int,
    open_edges: Sequence[EdgeKey],
    connected_components: Sequence[Set[int]],
) -> Any:
    if open_edges or len(connected_components) != 1:
        return None
    return int((2 - euler_characteristic) / 2)


def _duplicate_faces(faces: Sequence[FaceTuple], face_ids: Sequence[str]) -> List[Dict[str, str]]:
    seen: Dict[Tuple[int, ...], str] = {}
    duplicates = []
    for index, face in enumerate(faces):
        key = tuple(sorted(face))
        if key in seen:
            duplicates.append({"original": seen[key], "duplicate": face_ids[index]})
        else:
            seen[key] = face_ids[index]
    return duplicates


def _degenerate_edges(
    vertices: Sequence[VectorTuple],
    edge_to_faces: Dict[EdgeKey, List[int]],
    edge_ids: Dict[EdgeKey, str],
) -> List[str]:
    return [
        edge_ids[edge]
        for edge in sorted(edge_to_faces)
        if _distance(vertices[edge[0]], vertices[edge[1]]) <= 1e-12
    ]


def _distance(a: VectorTuple, b: VectorTuple) -> float:
    return _length(_subtract(a, b))


def _subtract(a: VectorTuple, b: VectorTuple) -> VectorTuple:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: VectorTuple, b: VectorTuple) -> VectorTuple:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: VectorTuple, b: VectorTuple) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _length(vector: VectorTuple) -> float:
    return math.sqrt(_dot(vector, vector))


def _vector_dict(vector: VectorTuple) -> Dict[str, float]:
    return {"x": vector[0], "y": vector[1], "z": vector[2]}
