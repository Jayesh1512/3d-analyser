"""High-level analysis pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional, Union

from three_d_analyser.exceptions import UnsupportedFormatError
from three_d_analyser.extractors.mesh_extractor import MeshExtractor
from three_d_analyser.extractors.occ_shape_extractor import OccShapeExtractor
from three_d_analyser.loaders.base import LoadedModel
from three_d_analyser.loaders.iges_loader import IgesLoader
from three_d_analyser.loaders.mesh_loader import MeshLoader, MeshModel
from three_d_analyser.loaders.step_loader import StepLoader
from three_d_analyser.schema import ModelDocument
from three_d_analyser.serializers.yaml_serializer import write_yaml


PathLike = Union[str, Path]


def analyse_file(input_path: PathLike, output_path: Optional[PathLike] = None) -> ModelDocument:
    path = Path(input_path)
    loader = _loader_for(path)
    loaded_model = loader.load(path)
    document = _extract(loaded_model)

    if output_path is not None:
        write_yaml(document.to_dict(), Path(output_path))

    return document


def _loader_for(path: Path) -> Any:
    step_loader = StepLoader()
    if step_loader.can_load(path):
        return step_loader
    iges_loader = IgesLoader()
    if iges_loader.can_load(path):
        return iges_loader
    mesh_loader = MeshLoader()
    if mesh_loader.can_load(path):
        return mesh_loader
    raise UnsupportedFormatError(
        "Unsupported input format "
        f"'{path.suffix}'. Supported formats: .step, .stp, .iges, .igs, "
        ".obj, .stl, .ply, .gltf, .glb."
    )


def _extract(loaded_model: LoadedModel) -> ModelDocument:
    if isinstance(loaded_model.shape, MeshModel):
        return MeshExtractor(loaded_model).extract()
    return OccShapeExtractor(loaded_model).extract()
