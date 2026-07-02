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

## 9. GitHub push rules (two-repo workflow)

This folder is **its own Git repository**. It is also linked into [BOM Costing Studio](https://github.com/xragrawal/bom-costing-studio) as a **submodule** at `three-d-analyser-python-backend/`.

That means every backend change touches **two GitHub repos**:

| Repository | Remote | What gets pushed |
| --- | --- | --- |
| **This repo (backend)** | [Jayesh1512/3d-analyser](https://github.com/Jayesh1512/3d-analyser) | Python source, tests, API, `SETUP.md`, Vercel config |
| **Parent BOM repo** | [xragrawal/bom-costing-studio](https://github.com/xragrawal/bom-costing-studio) | Only the **submodule pointer** (commit SHA), not individual backend files |

### Rules

1. **Commit backend code inside this folder** — never `git add three-d-analyser-python-backend/*.py` from the BOM repo root. Always `cd` into this directory first.
2. **Push this repo first** — backend changes must be on GitHub (`3d-analyser`) before teammates can use them via the submodule.
3. **Then bump the submodule in the parent repo** — after pushing here, stage the updated pointer in BOM Costing Studio so the parent records which backend commit it uses.
4. **Default branch is `main`** — push to `origin main` unless you are intentionally using another branch.
5. **Do not commit `.venv/`, `.vercel/`, or `output/`** — they are gitignored here; keep secrets out of both repos.
6. **Clone with submodules** — collaborators cloning the BOM repo need `git submodule update --init --recursive` or `git clone --recurse-submodules`.

### Manual push (step by step)

**Step A — push backend changes (this repo):**

```bash
cd three-d-analyser-python-backend   # or stay here if already in this folder

git status
git add .
git commit -m "feat: describe your backend change"
git push origin main
```

**Step B — update the parent BOM repo submodule pointer:**

```bash
cd ..   # BOM Costing Studio repo root

git add three-d-analyser-python-backend
git commit -m "chore: bump three-d-analyser-python-backend submodule"
git push origin main
```

The parent repo stores a **gitlink** (submodule pointer) to a specific commit on `3d-analyser` — not a copy of the files.

### One-command helper (from BOM repo root)

```bash
./scripts/sync-python-backend.sh "feat: your commit message"
```

This script:

1. Commits and pushes any pending changes **inside** `three-d-analyser-python-backend/` to `3d-analyser`
2. Stages the updated submodule pointer in the parent repo
3. Prints the parent commit command if the pointer changed

Finish with:

```bash
git commit -m "chore: bump three-d-analyser-python-backend submodule"
git push origin main
```

### Pull latest backend (for BOM repo collaborators)

From the **BOM Costing Studio root**:

```bash
git submodule update --init --recursive three-d-analyser-python-backend
```

To fetch the newest backend commit on `main`:

```bash
git submodule update --remote three-d-analyser-python-backend
```

Then commit the updated pointer in the parent repo if you want the team pinned to that version.

### Standalone clone (backend repo only)

If you cloned [Jayesh1512/3d-analyser](https://github.com/Jayesh1512/3d-analyser) directly (not via the BOM submodule):

```bash
git clone https://github.com/Jayesh1512/3d-analyser.git
cd 3d-analyser
git push origin main
```

No submodule bump is needed — there is no parent repo. Changes still deploy from this repo to Vercel.

### Quick reference

```
Edit files in three-d-analyser-python-backend/
        │
        ▼
git commit + git push  ──►  github.com/Jayesh1512/3d-analyser
        │
        ▼
cd .. (BOM root)
git add three-d-analyser-python-backend
git commit + git push  ──►  github.com/xragrawal/bom-costing-studio
```

Or use `./scripts/sync-python-backend.sh "message"` from the BOM root for steps 1–2 (then commit the parent).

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
