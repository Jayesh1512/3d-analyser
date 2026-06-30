"""OpenCascade shape traversal and Phase 1 entity extraction."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from three_d_analyser.exceptions import DependencyUnavailableError
from three_d_analyser.loaders.base import LoadedModel
from three_d_analyser.schema import EntityIdFactory, ModelDocument, make_empty_document


class OccShapeExtractor:
    """Extracts a conservative YAML document from an OpenCascade shape."""

    def __init__(self, loaded_model: LoadedModel) -> None:
        self.loaded_model = loaded_model
        self.ids = EntityIdFactory()

    def extract(self) -> ModelDocument:
        try:
            from OCP.Bnd import Bnd_Box
            from OCP.BRepBndLib import BRepBndLib
            from OCP.BRepGProp import BRepGProp
            from OCP.BRepAdaptor import BRepAdaptor_Surface
            from OCP.GProp import GProp_GProps
            from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
            from OCP.TopAbs import (
                TopAbs_EDGE,
                TopAbs_FACE,
                TopAbs_SHELL,
                TopAbs_SOLID,
                TopAbs_VERTEX,
                TopAbs_WIRE,
            )
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopTools import TopTools_IndexedMapOfShape
            from OCP.TopoDS import TopoDS
        except ImportError as exc:
            raise DependencyUnavailableError(
                "OpenCascade extraction requires the OCP module."
            ) from exc

        shape = self.loaded_model.shape
        document = make_empty_document(Path(self.loaded_model.path), self.loaded_model.source_format)
        document.metadata.kernel = self.loaded_model.kernel

        document.geometry = {
            "bounding_box": self._bounding_box(Bnd_Box, BRepBndLib, shape),
            "surface_area": self._surface_area(GProp_GProps, BRepGProp, shape),
            "volume": self._volume(GProp_GProps, BRepGProp, shape),
            "center_of_mass": self._center_of_mass(GProp_GProps, BRepGProp, shape),
            "convex_hull": None,
            "oriented_bounding_box": None,
            "principal_axes": [],
            "inertia_tensor": [],
            "maximum_extents": None,
            "minimum_extents": None,
        }

        bodies = self._extract_bodies(
            TopTools_IndexedMapOfShape,
            TopExp_Explorer,
            TopAbs_SOLID,
            TopAbs_FACE,
            Bnd_Box,
            BRepBndLib,
            GProp_GProps,
            BRepGProp,
            TopoDS,
            shape,
        )
        shells = self._extract_mapped_entities(
            TopTools_IndexedMapOfShape, TopExp_Explorer, shape, TopAbs_SHELL, "shell", "shell"
        )
        faces = self._extract_faces(
            TopTools_IndexedMapOfShape,
            TopExp_Explorer,
            BRepAdaptor_Surface,
            GeomAbs_Plane,
            GeomAbs_Cylinder,
            TopoDS,
            shape,
            TopAbs_FACE,
        )
        loops = self._extract_mapped_entities(
            TopTools_IndexedMapOfShape, TopExp_Explorer, shape, TopAbs_WIRE, "loop", "loop"
        )
        edges = self._extract_mapped_entities(
            TopTools_IndexedMapOfShape, TopExp_Explorer, shape, TopAbs_EDGE, "edge", "edge"
        )
        vertices = self._extract_mapped_entities(
            TopTools_IndexedMapOfShape, TopExp_Explorer, shape, TopAbs_VERTEX, "vertex", "vertex"
        )

        document.entities.update(
            {
                "bodies": bodies,
                "shells": shells,
                "faces": faces,
                "loops": loops,
                "edges": edges,
                "vertices": vertices,
                "features": [],
            }
        )
        document.topology = {
            "body_count": len(bodies),
            "shell_count": len(shells),
            "face_count": len(faces),
            "loop_count": len(loops),
            "edge_count": len(edges),
            "vertex_count": len(vertices),
            "connected_components": None,
            "euler_characteristic": None,
            "genus": None,
            "boundary_components": None,
            "open_edges": [],
            "non_manifold_edges": [],
            "face_type_counts": _count_by_key(faces, "geometry", "surface_type"),
        }
        document.measurements = {
            "global": {
                "surface_area": document.geometry.get("surface_area"),
                "volume": document.geometry.get("volume"),
                "center_of_mass": document.geometry.get("center_of_mass"),
                "bounding_box": document.geometry.get("bounding_box"),
            }
        }
        return document

    def _extract_mapped_entities(
        self,
        map_cls: Any,
        explorer_cls: Any,
        shape: Any,
        top_abs_kind: Any,
        id_prefix: str,
        entity_type: str,
    ) -> List[Dict[str, Any]]:
        mapped = self._mapped_shapes(map_cls, explorer_cls, shape, top_abs_kind)
        entities: List[Dict[str, Any]] = []
        for _shape in mapped:
            entity_id = self.ids.next(id_prefix)
            entities.append(
                {
                    "id": entity_id,
                    "type": entity_type,
                    "geometry": {},
                    "parameters": {},
                    "relationships": {},
                    "measurements": {},
                }
            )
        return entities

    def _extract_bodies(
        self,
        map_cls: Any,
        explorer_cls: Any,
        solid_kind: Any,
        face_kind: Any,
        box_cls: Any,
        bnd_lib: Any,
        props_cls: Any,
        brep_gprop: Any,
        topods: Any,
        shape: Any,
    ) -> List[Dict[str, Any]]:
        bodies: List[Dict[str, Any]] = []
        solids = self._mapped_shapes(map_cls, explorer_cls, shape, solid_kind)
        for index, solid_shape in enumerate(solids, 1):
            solid = topods.Solid_s(solid_shape)
            entity_id = self.ids.next("body")
            bounding_box = self._bounding_box(box_cls, bnd_lib, solid)
            extents = _extents_from_bounding_box(bounding_box)
            face_count = len(self._mapped_shapes(map_cls, explorer_cls, solid, face_kind))
            bodies.append(
                {
                    "id": entity_id,
                    "name": f"Body{index}",
                    "type": "body",
                    "geometry": {"bounding_box": bounding_box},
                    "parameters": {},
                    "relationships": {},
                    "measurements": {
                        "surface_area": self._surface_area(props_cls, brep_gprop, solid),
                        "volume": self._volume(props_cls, brep_gprop, solid),
                        "center_of_mass": self._center_of_mass(props_cls, brep_gprop, solid),
                        "extents": extents,
                        "face_count": face_count,
                    },
                }
            )
        return bodies

    def _extract_faces(
        self,
        map_cls: Any,
        explorer_cls: Any,
        surface_cls: Any,
        plane_type: Any,
        cylinder_type: Any,
        topods: Any,
        shape: Any,
        face_kind: Any,
    ) -> List[Dict[str, Any]]:
        faces: List[Dict[str, Any]] = []
        for face_shape in self._mapped_shapes(map_cls, explorer_cls, shape, face_kind):
            entity_id = self.ids.next("face")
            surface_type = "unknown"
            try:
                surface = surface_cls(topods.Face_s(face_shape))
                surface_kind = surface.GetType()
                if surface_kind == plane_type:
                    surface_type = "plane"
                elif surface_kind == cylinder_type:
                    surface_type = "cylinder"
                else:
                    surface_type = str(surface_kind).split(".")[-1].replace("GeomAbs_", "").lower()
            except Exception:
                surface_type = "unknown"

            faces.append(
                {
                    "id": entity_id,
                    "type": "face",
                    "geometry": {"surface_type": surface_type},
                    "parameters": {},
                    "relationships": {},
                    "measurements": {},
                }
            )
        return faces

    def _mapped_shapes(
        self,
        map_cls: Any,
        explorer_cls: Any,
        shape: Any,
        top_abs_kind: Any,
    ) -> List[Any]:
        mapped = map_cls()
        try:
            from OCP.TopExp import TopExp

            TopExp.MapShapes_s(shape, top_abs_kind, mapped)
            return [mapped.FindKey(index) for index in range(1, mapped.Extent() + 1)]
        except Exception:
            shapes: List[Any] = []
            explorer = explorer_cls(shape, top_abs_kind)
            while explorer.More():
                shapes.append(explorer.Current())
                explorer.Next()
            return shapes

    def _bounding_box(self, box_cls: Any, bnd_lib: Any, shape: Any) -> Optional[Dict[str, Any]]:
        box = box_cls()
        _call_occ_static(bnd_lib, ("Add_s", "Add"), shape, box)
        if box.IsVoid():
            return None
        xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
        return {
            "min": {"x": xmin, "y": ymin, "z": zmin},
            "max": {"x": xmax, "y": ymax, "z": zmax},
        }

    def _surface_area(self, props_cls: Any, brep_gprop: Any, shape: Any) -> Optional[float]:
        props = props_cls()
        _call_occ_static(brep_gprop, ("SurfaceProperties_s", "SurfaceProperties"), shape, props)
        return float(props.Mass())

    def _volume(self, props_cls: Any, brep_gprop: Any, shape: Any) -> Optional[float]:
        props = props_cls()
        _call_occ_static(brep_gprop, ("VolumeProperties_s", "VolumeProperties"), shape, props)
        return float(props.Mass())

    def _center_of_mass(self, props_cls: Any, brep_gprop: Any, shape: Any) -> Optional[Dict[str, float]]:
        props = props_cls()
        _call_occ_static(brep_gprop, ("VolumeProperties_s", "VolumeProperties"), shape, props)
        point = props.CentreOfMass()
        return {"x": float(point.X()), "y": float(point.Y()), "z": float(point.Z())}


def _call_occ_static(owner: Any, names: tuple, *args: Any) -> Any:
    for name in names:
        method = getattr(owner, name, None)
        if method is not None:
            return method(*args)
    available = ", ".join(names)
    raise AttributeError(f"OpenCascade binding does not expose any of: {available}")


def _extents_from_bounding_box(bounding_box: Optional[Dict[str, Any]]) -> Optional[Dict[str, float]]:
    if not bounding_box:
        return None
    return {
        axis: bounding_box["max"][axis] - bounding_box["min"][axis]
        for axis in ("x", "y", "z")
    }


def _count_by_key(items: List[Dict[str, Any]], outer_key: str, inner_key: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for item in items:
        value = item.get(outer_key, {}).get(inner_key)
        if value is not None:
            counts[value] = counts.get(value, 0) + 1
    return counts
