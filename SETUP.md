# 3D Analyser Python Backend — Setup Guide

This folder is the **Python/FastAPI backend** for the in-app **3D-Analyser** feature in BOM Costing Studio. It analyzes CAD and mesh files and returns weldment-style CSV output.

It is a **separate Git repository** (nested inside the BOM Costing Studio monorepo as a submodule):

| Item | Value |
| --- | --- |
| Submodule path | `three-d-analyser-python-backend/` |
| Remote repository | [https://github.com/Jayesh1512/3d-analyser.git](https://github.com/Jayesh1512/3d-analyser.git) |
| Production API (Vercel) | [https://three-d-analyser.vercel.app](https://three-d-analyser.vercel.app) |

---

## Prerequisites

- **Python 3.9+** (project recommends **3.12** — see `.python-version`)
- **Git**
- Optional: **[Vercel CLI](https://vercel.com/docs/cli)** for local production-parity routing and deployment
- Optional: **OpenCascade** via `cadquery-ocp` for STEP/IGES support (not available on Vercel serverless)

---

## 1. First-time clone (BOM Costing Studio)

If you cloned the parent repo without submodules:

```bash
git submodule update --init --recursive three-d-analyser-python-backend
```

Or clone with submodules in one step:

```bash
git clone --recurse-submodules https://github.com/xragrawal/bom-costing-studio.git
```

---

## 2. Python environment

From this directory (`three-d-analyser-python-backend/`):

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -e ".[api]"
```

### Optional extras

```bash
# STEP / IGES import (local only — not on Vercel)
pip install -e ".[cad]"

# PyYAML serializer (if you use YAML output paths)
pip install -e ".[yaml]"

# Dev / pytest
pip install -e ".[dev]"
```

---

## 3. Run tests

```bash
source .venv/bin/activate
PYTHONPATH=src python3 -m unittest discover -s tests
```

Tests run without OpenCascade installed.

---

## 4. CLI usage

```bash
source .venv/bin/activate
PYTHONPATH=src python3 -m three_d_analyser.cli tests/fixtures/square.obj --output output/square.yaml
PYTHONPATH=src python3 -m three_d_analyser.cli model.step --output model.csv
```

After editable install, you can also use:

```bash
3d-analyser model.obj --output model.yaml
3d-analyser-ui
```

---

## 5. Local API server

Start the FastAPI app (same entrypoint used on Vercel):

```bash
source .venv/bin/activate
pip install -e ".[api]"
uvicorn api.index:app --reload --port 8765
```

- API: `http://127.0.0.1:8765/api/analyze`
- Health: `http://127.0.0.1:8765/api/health`
- UI: `http://127.0.0.1:8765/`

### Example request

```bash
curl -X POST "http://127.0.0.1:8765/api/analyze" \
  -F "model=@tests/fixtures/square.obj" \
  -F "material=Steel" \
  -F "density=0.00785"
```

### Point the BOM frontend at your local API

In `bom_costing_tool.tsx`, temporarily set:

```ts
const THREE_D_ANALYSER_API_URL = "http://127.0.0.1:8765/api/analyze";
```

Or add a Vite dev proxy in `vite.config.ts` if you prefer same-origin `/api/analyze` during development.

---

## 6. Vercel local dev (production routing)

```bash
npm i -g vercel
vercel login
vercel dev
```

This mirrors Vercel routing (`vercel.json`, serverless limits, static UI).

---

## 7. Deploy to Vercel

From this directory:

```bash
vercel          # preview
vercel --prod   # production
```

### Vercel notes

- **Works on Vercel:** mesh formats (`.obj`, `.stl`, `.ply`, `.gltf`, `.glb`), `POST /api/analyze`, `GET /api/health`, static UI
- **Not on Vercel:** STEP/IGES (requires `cadquery-ocp` / OpenCascade)
- **Upload limit:** ~4.5 MB platform cap; API defaults to 4 MB (`MAX_UPLOAD_BYTES` env var)
- **Timeout:** 60s (`vercel.json`)

Dependencies are installed from `requirements.txt` and the local package in `pyproject.toml`.

---

## 8. Supported file formats

| Format | Extensions | Local (with OCP) | Vercel |
| --- | --- | --- | --- |
| Mesh | `.obj`, `.stl`, `.ply`, `.gltf`, `.glb` | Yes | Yes |
| CAD | `.step`, `.stp`, `.iges`, `.igs` | Yes (with `[cad]`) | No |

---

## 9. Git workflow — sync changes to GitHub

This folder has its **own `.git` directory**. Commits here go to **[Jayesh1512/3d-analyser](https://github.com/Jayesh1512/3d-analyser)**, not directly to the BOM Costing Studio repo.

### Edit backend code and push to the backend repo

```bash
cd three-d-analyser-python-backend

git status
git add .
git commit -m "feat: describe your backend change"
git push origin main
```

### Update the parent BOM repo to track the new backend commit

After pushing the backend, from the **BOM Costing Studio root**:

```bash
cd ..
git add three-d-analyser-python-backend
git commit -m "chore: bump three-d-analyser-python-backend submodule"
git push
```

The parent repo stores a **gitlink** (submodule pointer) to a specific commit on `3d-analyser`.

### One-command helper (from BOM repo root)

```bash
./scripts/sync-python-backend.sh "feat: your commit message"
```

This script commits and pushes inside the submodule, then stages the updated submodule pointer in the parent repo.

### Pull latest backend in the parent repo

```bash
git submodule update --remote three-d-analyser-python-backend
```

---

## 10. Project layout

```
three-d-analyser-python-backend/
├── api/                 # FastAPI entrypoint (Vercel serverless)
├── src/three_d_analyser/  # Core analyser package
├── tests/               # Unit tests
├── public/              # Static upload UI assets
├── pyproject.toml       # Package metadata & optional deps
├── requirements.txt     # Vercel/runtime deps
├── vercel.json          # Vercel function config
├── PRD.md               # Product requirements
└── SETUP.md             # This file
```

---

## Troubleshooting

| Issue | Fix |
| --- | --- |
| `ModuleNotFoundError: three_d_analyser` | Run `pip install -e ".[api]"` or set `PYTHONPATH=src` |
| STEP upload fails on Vercel | Expected — use mesh formats or run locally with `[cad]` |
| Submodule folder empty after clone | Run `git submodule update --init --recursive` |
| CORS errors from local frontend | Backend enables `allow_origins=["*"]`; use full URL or a Vite proxy |
| Large upload rejected | Reduce file size or adjust `MAX_UPLOAD_BYTES` within Vercel limits |

---

For backend feature details, see [README.md](README.md) and [PRD.md](PRD.md).
