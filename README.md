# three-d-analyser

Build for the PRD in [PRD.md](PRD.md): a 3D model analyser that produces a deterministic YAML representation of model metadata, geometry, topology, entities, relationships, measurements, manufacturing hints, and quality checks.

## Current scope

This initial build provides:

- A Python package scaffold.
- A command-line entry point: `3d-analyser`.
- A stable internal document schema.
- A dependency-light YAML serializer.
- STEP and IGES routing through an optional OpenCascade extraction path.
- Built-in mesh loading for OBJ, STL, PLY, GLTF, and GLB.
- Mesh extraction for bounding boxes, surface area, approximate volume, vertices, edges, faces, loops, adjacency, Euler characteristic, open edges, non-manifold edges, duplicate faces, and degenerate geometry.
- Unit tests that run without a CAD kernel installed.

The actual CAD import path requires an OpenCascade Python binding. The first supported adapter targets the `OCP` module distributed by packages such as `cadquery-ocp`.

## Usage

```bash
PYTHONPATH=src python3 -m three_d_analyser.cli model.obj --output model.yaml
```

Weldment-style CSV output is also supported:

```bash
PYTHONPATH=src python3 -m three_d_analyser.cli model.step --output model.csv
```

Run the local browser UI:

```bash
PYTHONPATH=src python3 -m three_d_analyser.web_app
```

or after installation:

```bash
3d-analyser model.obj --output model.yaml
```

STEP and IGES files require an OpenCascade Python binding. Mesh formats use the built-in parser and do not require extra dependencies.

## Development

Run the standard-library test suite:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

Install optional CAD support separately when ready:

```bash
python3 -m pip install "cadquery-ocp>=7.7"
```
