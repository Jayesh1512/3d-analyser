"""Small local web UI for uploading models and viewing CSV output."""

from __future__ import annotations

import argparse
import cgi
import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from three_d_analyser.analyze_service import (
    DEFAULT_DENSITY_G_PER_MM3,
    DEFAULT_MATERIAL,
    LOCAL_MAX_UPLOAD_BYTES,
    analyze_uploaded_model,
    error_response,
)


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
PROJECT_ROOT = Path(__file__).resolve().parents[2]
INDEX_HTML_PATH = PROJECT_ROOT / "public" / "index.html"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="3d-analyser-ui",
        description="Run a local upload UI for 3D analyser CSV output.",
    )
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    os.environ.setdefault("MAX_UPLOAD_BYTES", str(LOCAL_MAX_UPLOAD_BYTES))
    args = build_parser().parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), AnalyserRequestHandler)
    url = f"http://{args.host}:{server.server_port}"
    print(f"3D analyser UI running at {url}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping 3D analyser UI")
    finally:
        server.server_close()
    return 0


class AnalyserRequestHandler(BaseHTTPRequestHandler):
    server_version = "ThreeDAnalyserUI/0.1"

    def do_GET(self) -> None:
        if self.path in {"/", "/index.html"}:
            self._send_html(_load_index_html())
            return
        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if self.path != "/api/analyze":
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        try:
            uploaded = _read_upload(self)
            payload = analyze_uploaded_model(
                file_content=uploaded["content"],
                filename=uploaded["filename"],
                material=uploaded["material"],
                density_g_per_mm3=uploaded["density"],
            )
            self._send_json(payload)
        except Exception as exc:
            body, status_code = error_response(exc)
            self._send_json(body, status=HTTPStatus(status_code))

    def log_message(self, format: str, *args: Any) -> None:
        print("%s - - %s" % (self.address_string(), format % args))

    def _send_html(self, html: str) -> None:
        data = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: Dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def _load_index_html() -> str:
    if not INDEX_HTML_PATH.is_file():
        raise FileNotFoundError(f"UI file not found: {INDEX_HTML_PATH}")
    return INDEX_HTML_PATH.read_text(encoding="utf-8")


def _read_upload(handler: BaseHTTPRequestHandler) -> Dict[str, Any]:
    content_length = int(handler.headers.get("Content-Length", "0"))
    if content_length <= 0:
        raise ValueError("No upload data received.")

    form = cgi.FieldStorage(
        fp=handler.rfile,
        headers=handler.headers,
        environ={
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": handler.headers.get("Content-Type", ""),
            "CONTENT_LENGTH": str(content_length),
        },
    )
    file_item = form["model"] if "model" in form else None
    if file_item is None or not getattr(file_item, "filename", ""):
        raise ValueError("Choose a model file first.")

    filename = Path(file_item.filename).name
    content = file_item.file.read()
    return {
        "content": content,
        "filename": filename,
        "material": _field_value(form, "material", DEFAULT_MATERIAL),
        "density": _field_float(form, "density", DEFAULT_DENSITY_G_PER_MM3),
    }


def _field_value(form: cgi.FieldStorage, name: str, default: str) -> str:
    if name not in form:
        return default
    value = form.getfirst(name, default)
    return str(value).strip() or default


def _field_float(form: cgi.FieldStorage, name: str, default: float) -> float:
    if name not in form:
        return default
    value = form.getfirst(name, str(default))
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number.") from exc


if __name__ == "__main__":
    raise SystemExit(main())
