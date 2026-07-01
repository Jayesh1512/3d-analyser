"""FastAPI entrypoint for Vercel deployment."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure src-layout package imports work if the wheel is not installed.
_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if _SRC_DIR.is_dir() and str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from three_d_analyser.analyze_service import (
    DEFAULT_DENSITY_G_PER_MM3,
    DEFAULT_MATERIAL,
    analyze_uploaded_model,
    error_response,
)

app = FastAPI(
    title="3D Analyser API",
    description="Upload a CAD or mesh model and receive weldment-style CSV output.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse)
@app.get("/index.html", response_class=HTMLResponse)
def index() -> str:
    html_path = Path(__file__).resolve().parent / "ui.html"
    return html_path.read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze(
    model: UploadFile = File(...),
    material: str = Form(DEFAULT_MATERIAL),
    density: float = Form(DEFAULT_DENSITY_G_PER_MM3),
) -> JSONResponse:
    filename = model.filename or ""
    content = await model.read()
    try:
        payload = analyze_uploaded_model(
            file_content=content,
            filename=filename,
            material=material.strip() or DEFAULT_MATERIAL,
            density_g_per_mm3=density,
        )
        return JSONResponse(payload)
    except Exception as exc:
        body, status_code = error_response(exc)
        return JSONResponse(body, status_code=status_code)
