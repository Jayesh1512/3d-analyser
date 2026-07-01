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

## Deploy to Vercel

This project includes a FastAPI server for Vercel serverless deployment.

### What works on Vercel

- `POST /api/analyze` — upload a model and receive weldment CSV JSON
- `GET /api/health` — health check
- `/` — static upload UI from `public/index.html`
- Mesh formats: `.obj`, `.stl`, `.ply`, `.gltf`, `.glb`

### Vercel limitations

- STEP and IGES require OpenCascade (`cadquery-ocp`), which is not available in Vercel's Python runtime. Those uploads return a clear error.
- Request body size is limited to about 4.5 MB on Vercel. The API defaults to a 4 MB upload cap. Set `MAX_UPLOAD_BYTES` in the Vercel project environment if you need a different limit within platform bounds.
- Function timeout is configured to 60 seconds in `vercel.json`.

### Deploy

1. Install the [Vercel CLI](https://vercel.com/docs/cli) and log in.
2. From the project root:

```bash
npm i -g vercel
vercel
```

3. For production:

```bash
vercel --prod
```

Vercel detects the Python app from `api/index.py` and installs dependencies from `requirements.txt` plus the local package from `pyproject.toml`.

### Local API development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[api]"
uvicorn api.index:app --reload --port 8765
```

Open `http://127.0.0.1:8765` for the API. Serve `public/index.html` separately, or use `vercel dev` to mirror production routing:

```bash
vercel dev
```

### API example

```bash
curl -X POST "https://your-deployment.vercel.app/api/analyze" \
  -F "model=@tests/fixtures/square.obj" \
  -F "material=Steel" \
  -F "density=0.00785"
```

Response:

```json
{
  "filename": "square.obj",
  "yaml_filename": "square.yaml",
  "yaml": "schema_version: ...\n",
  "csv_filename": "square.csv",
  "csv": "Category,Body/ID,..."
}
```
