"""CSV serializer matching the weldment summary structure."""

from __future__ import annotations

import csv
from io import StringIO
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


WELDMENT_COLUMNS = [
    "Category",
    "Body/ID",
    "Feature Description",
    "Count",
    "Dim1_mm",
    "Dim2_mm",
    "Dim3_mm",
    "Angle_deg",
    "Notes",
]


def dump_weldment_csv(
    document: Dict[str, Any],
    material: str = "Steel",
    density_g_per_mm3: float = 0.00785,
) -> str:
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=WELDMENT_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(weldment_rows(document, material, density_g_per_mm3))
    return buffer.getvalue()


def write_weldment_csv(
    document: Dict[str, Any],
    output_path: Path,
    material: str = "Steel",
    density_g_per_mm3: float = 0.00785,
) -> None:
    output_path.write_text(
        dump_weldment_csv(document, material, density_g_per_mm3),
        encoding="utf-8",
    )


def weldment_rows(
    document: Dict[str, Any],
    material: str = "Steel",
    density_g_per_mm3: float = 0.00785,
) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    geometry = document.get("geometry", {})
    topology = document.get("topology", {})
    entities = document.get("entities", {})
    bodies = entities.get("bodies", [])

    bounding_box = geometry.get("bounding_box")
    extents = _extents_from_bounding_box(bounding_box)
    if extents:
        rows.extend(
            [
                _row("Overall Dimensions", "Assembly", "Bounding Box (X)", 1, extents["x"], notes="Width (X-axis)"),
                _row("Overall Dimensions", "Assembly", "Bounding Box (Y)", 1, extents["y"], notes="Depth (Y-axis)"),
                _row("Overall Dimensions", "Assembly", "Bounding Box (Z)", 1, extents["z"], notes="Height (Z-axis)"),
            ]
        )

    volume = geometry.get("volume")
    surface_area = geometry.get("surface_area")
    body_count = topology.get("body_count") or len(bodies)
    body_note = f"All {body_count} bodies" if body_count else "Assembly"
    if volume is not None:
        mass_g = float(volume) * density_g_per_mm3
        rows.append(_row("Mass Properties", "Assembly", "Total Volume (mm3)", 1, volume, notes=body_note))
        rows.append(_row("Mass Properties", "Assembly", "Total Mass (g)", 1, mass_g, notes=body_note))
        rows.append(_row("Mass Properties", "Assembly", "Total Mass (kg)", 1, mass_g / 1000.0, notes=body_note))
    if surface_area is not None:
        rows.append(
            _row("Mass Properties", "Assembly", "Total Surface Area (mm2)", 1, surface_area, notes=body_note)
        )
    rows.append(
        _row(
            "Mass Properties",
            "Assembly",
            "Material",
            1,
            notes=f"{material} (density {density_g_per_mm3:g} g/mm3)",
        )
    )

    for index, body in enumerate(bodies, 1):
        rows.append(_body_row(body, index, density_g_per_mm3))

    rows.extend(_feature_summary_rows(topology))
    rows.extend(_topology_rows(topology, body_count))
    return rows


def _body_row(body: Dict[str, Any], index: int, density_g_per_mm3: float) -> Dict[str, str]:
    measurements = body.get("measurements", {})
    extents = measurements.get("extents") or _extents_from_bounding_box(
        body.get("geometry", {}).get("bounding_box")
    )
    body_id = body.get("name") or f"Body{index}"
    volume = measurements.get("volume")
    mass = float(volume) * density_g_per_mm3 if volume is not None else None
    classification, description = _classify_body(extents)
    notes = []
    if mass is not None:
        notes.append(f"Mass={_format_number(mass)}g")
    if volume is not None:
        notes.append(f"Volume={_format_number(volume)}mm3")
    return _row(
        classification,
        body_id,
        description,
        1,
        extents.get("x") if extents else None,
        extents.get("y") if extents else None,
        extents.get("z") if extents else None,
        notes="; ".join(notes) if notes else None,
    )


def _feature_summary_rows(topology: Dict[str, Any]) -> List[Dict[str, str]]:
    face_counts = topology.get("face_type_counts", {})
    cylindrical = face_counts.get("cylinder", 0)
    rows = [
        _row(
            "Cylindrical Feature",
            "CYL-01",
            "Cylindrical Faces",
            cylindrical,
            notes="Detected cylindrical surfaces; diameters not inferred yet",
        ),
        _row("Hole Feature (Parametric)", "N/A", "Hole Features", 0, notes="Not inferred yet"),
        _row("Thread Feature", "N/A", "Thread Features", 0),
        _row("Fillet Feature", "N/A", "Fillet Features", 0),
        _row("Chamfer Feature", "N/A", "Chamfer Features", 0),
        _row("Shell Feature", "N/A", "Shell Features", 0),
        _row("Draft Feature", "N/A", "Draft Angle Features", 0),
        _row("Rib Feature", "N/A", "Rib Features", 0),
        _row("Pattern (Rect)", "N/A", "Rectangular Pattern", 0),
        _row("Pattern (Circ)", "N/A", "Circular Pattern", 0),
        _row("Mirror", "N/A", "Mirror Feature", 0),
        _row("Sheet Metal", "N/A", "Sheet Metal Bends", 0, notes="Not inferred / not sheet metal"),
        _row("Sheet Metal", "N/A", "Flanges", 0),
        _row("Sheet Metal", "N/A", "Flat Pattern", 0),
        _row("Sheet Metal", "N/A", "Cutouts", 0),
    ]
    return rows


def _topology_rows(topology: Dict[str, Any], body_count: int) -> List[Dict[str, str]]:
    face_counts = topology.get("face_type_counts", {})
    note = f"Across all {body_count} bodies" if body_count else "Across model"
    return [
        _row("Face Topology", "Assembly", "Total Faces", topology.get("face_count", 0), notes=note),
        _row("Face Topology", "Assembly", "Planar Faces", face_counts.get("plane", 0), notes="Detected planar surfaces"),
        _row(
            "Face Topology",
            "Assembly",
            "Cylindrical Faces",
            face_counts.get("cylinder", 0),
            notes="Detected cylindrical surfaces",
        ),
        _row("Face Topology", "Assembly", "Total Edges", topology.get("edge_count", 0), notes=note),
        _row("Face Topology", "Assembly", "Total Vertices", topology.get("vertex_count", 0), notes=note),
        _row(
            "Face Topology",
            "Assembly",
            "Open Edges",
            len(topology.get("open_edges", [])),
            notes="Quality boundary check",
        ),
        _row(
            "Face Topology",
            "Assembly",
            "Non-Manifold Edges",
            len(topology.get("non_manifold_edges", [])),
            notes="Quality manifold check",
        ),
    ]


def _classify_body(extents: Optional[Dict[str, float]]) -> tuple:
    if not extents:
        return "Body", "Body"
    axis_values = {"X": extents["x"], "Y": extents["y"], "Z": extents["z"]}
    sorted_dims = sorted(axis_values.items(), key=lambda item: item[1])
    shortest = sorted_dims[0][1]
    middle = sorted_dims[1][1]
    longest_axis, longest = sorted_dims[2]

    if middle > 0 and longest >= middle * 3.0:
        if longest_axis == "Z":
            return "Structural Tube", "Vertical Tube - Z-direction"
        return "Structural Tube", f"Horizontal Tube - {longest_axis}-direction"
    if shortest > 0 and shortest <= middle * 0.35:
        return "Gusset Plate", "Plate-like Body"
    return "Body", "Body Bounding Box"


def _extents_from_bounding_box(bounding_box: Optional[Dict[str, Any]]) -> Optional[Dict[str, float]]:
    if not bounding_box:
        return None
    return {
        axis: float(bounding_box["max"][axis]) - float(bounding_box["min"][axis])
        for axis in ("x", "y", "z")
    }


def _row(
    category: str,
    body_id: str,
    description: str,
    count: Any,
    dim1: Any = None,
    dim2: Any = None,
    dim3: Any = None,
    angle: Any = None,
    notes: Optional[str] = None,
) -> Dict[str, str]:
    return {
        "Category": category,
        "Body/ID": body_id,
        "Feature Description": description,
        "Count": str(count),
        "Dim1_mm": _format_cell(dim1),
        "Dim2_mm": _format_cell(dim2),
        "Dim3_mm": _format_cell(dim3),
        "Angle_deg": _format_cell(angle),
        "Notes": notes if notes else "NULL",
    }


def _format_cell(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, float):
        return _format_number(value)
    return str(value)


def _format_number(value: Any) -> str:
    return f"{float(value):.2f}"
