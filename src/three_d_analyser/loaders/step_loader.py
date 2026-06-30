"""STEP loading through an optional OpenCascade binding."""

from __future__ import annotations

from pathlib import Path

from three_d_analyser.exceptions import DependencyUnavailableError, ModelLoadError
from three_d_analyser.loaders.base import LoadedModel


class StepLoader:
    supported_suffixes = {".step", ".stp"}

    def can_load(self, path: Path) -> bool:
        return path.suffix.lower() in self.supported_suffixes

    def load(self, path: Path) -> LoadedModel:
        if not path.exists():
            raise ModelLoadError(f"Input file does not exist: {path}")
        if not self.can_load(path):
            raise ModelLoadError(f"Not a STEP file: {path}")

        try:
            from OCP.IFSelect import IFSelect_RetDone
            from OCP.STEPControl import STEPControl_Reader
        except ImportError as exc:
            raise DependencyUnavailableError(
                "STEP loading requires an OpenCascade Python binding. "
                "Install optional CAD support, for example: "
                'python3 -m pip install "cadquery-ocp>=7.7"'
            ) from exc

        reader = STEPControl_Reader()
        status = reader.ReadFile(str(path))
        if status != IFSelect_RetDone:
            raise ModelLoadError(f"OpenCascade could not read STEP file: {path}")

        reader.TransferRoots()
        shape = reader.OneShape()
        return LoadedModel(
            path=path,
            source_format="STEP",
            shape=shape,
            kernel="OpenCascade/OCP",
        )

