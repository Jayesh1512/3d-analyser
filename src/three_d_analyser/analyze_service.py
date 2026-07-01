"""Shared model analysis logic for CLI, local UI, and API handlers."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, Union

from three_d_analyser.exceptions import ThreeDAnalyserError
from three_d_analyser.pipeline import analyse_file
from three_d_analyser.serializers.weldment_csv_serializer import dump_weldment_csv
from three_d_analyser.serializers.yaml_serializer import dump_yaml

DEFAULT_MATERIAL = "Steel"
DEFAULT_DENSITY_G_PER_MM3 = 0.00785
DEFAULT_MAX_UPLOAD_BYTES = 4 * 1024 * 1024
LOCAL_MAX_UPLOAD_BYTES = 200 * 1024 * 1024

def max_upload_bytes() -> int:
    return int(os.environ.get("MAX_UPLOAD_BYTES", str(DEFAULT_MAX_UPLOAD_BYTES)))


def analyze_uploaded_model(
    file_content: bytes,
    filename: str,
    material: str = DEFAULT_MATERIAL,
    density_g_per_mm3: float = DEFAULT_DENSITY_G_PER_MM3,
) -> Dict[str, Any]:
    """Analyze uploaded model bytes and return CSV payload metadata."""
    if not file_content:
        raise ValueError("No upload data received.")
    if len(file_content) > max_upload_bytes():
        raise ValueError("Uploaded file is too large.")

    safe_name = Path(filename).name
    suffix = Path(safe_name).suffix
    if not suffix:
        raise ValueError("Uploaded file must have a supported extension.")

    temp_dir = Path(tempfile.mkdtemp(prefix="three-d-analyser-upload-"))
    upload_path = temp_dir / safe_name
    try:
        upload_path.write_bytes(file_content)
        return analyze_model_path(
            upload_path,
            source_filename=safe_name,
            material=material,
            density_g_per_mm3=density_g_per_mm3,
        )
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def analyze_model_path(
    path: Union[str, Path],
    source_filename: str | None = None,
    material: str = DEFAULT_MATERIAL,
    density_g_per_mm3: float = DEFAULT_DENSITY_G_PER_MM3,
) -> Dict[str, Any]:
    """Analyze a model on disk and return CSV payload metadata."""
    model_path = Path(path)
    filename = source_filename or model_path.name
    document = analyse_file(model_path)
    document_dict = document.to_dict()
    yaml_text = dump_yaml(document_dict)
    csv_text = dump_weldment_csv(
        document_dict,
        material=material,
        density_g_per_mm3=density_g_per_mm3,
    )
    stem = Path(filename).stem or "analysis"
    return {
        "filename": filename,
        "yaml_filename": f"{stem}.yaml",
        "yaml": yaml_text,
        "csv_filename": f"{stem}.csv",
        "csv": csv_text,
    }


def error_response(exc: Exception) -> tuple[Dict[str, str], int]:
    """Map analyser failures to HTTP-style status codes."""
    if isinstance(exc, ThreeDAnalyserError):
        return {"error": str(exc)}, 400
    if isinstance(exc, ValueError):
        return {"error": str(exc)}, 400
    return {"error": f"Unexpected processing error: {exc}"}, 500
