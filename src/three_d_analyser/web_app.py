"""Small local web UI for uploading models and viewing CSV output."""

from __future__ import annotations

import argparse
import cgi
import json
import shutil
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from three_d_analyser.exceptions import ThreeDAnalyserError
from three_d_analyser.pipeline import analyse_file
from three_d_analyser.serializers.weldment_csv_serializer import dump_weldment_csv


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_UPLOAD_BYTES = 200 * 1024 * 1024


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="3d-analyser-ui",
        description="Run a local upload UI for 3D analyser CSV output.",
    )
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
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
            self._send_html(INDEX_HTML)
            return
        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if self.path != "/api/analyze":
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        try:
            uploaded = self._read_upload()
            try:
                document = analyse_file(uploaded["path"])
                csv_text = dump_weldment_csv(
                    document.to_dict(),
                    material=uploaded["material"],
                    density_g_per_mm3=uploaded["density"],
                )
            finally:
                shutil.rmtree(uploaded["temp_dir"], ignore_errors=True)
            self._send_json(
                {
                    "filename": uploaded["filename"],
                    "csv_filename": f"{Path(uploaded['filename']).stem or 'analysis'}.csv",
                    "csv": csv_text,
                }
            )
        except ThreeDAnalyserError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._send_json(
                {"error": f"Unexpected processing error: {exc}"},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def log_message(self, format: str, *args: Any) -> None:
        print("%s - - %s" % (self.address_string(), format % args))

    def _read_upload(self) -> Dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            raise ValueError("No upload data received.")
        if content_length > MAX_UPLOAD_BYTES:
            raise ValueError("Uploaded file is too large.")

        form = cgi.FieldStorage(
            fp=self.rfile,
            headers=self.headers,
            environ={
                "REQUEST_METHOD": "POST",
                "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                "CONTENT_LENGTH": str(content_length),
            },
        )
        file_item = form["model"] if "model" in form else None
        if file_item is None or not getattr(file_item, "filename", ""):
            raise ValueError("Choose a model file first.")

        filename = Path(file_item.filename).name
        suffix = Path(filename).suffix
        if not suffix:
            raise ValueError("Uploaded file must have a supported extension.")

        temp_dir = Path(tempfile.mkdtemp(prefix="three-d-analyser-upload-"))
        upload_path = temp_dir / filename
        with upload_path.open("wb") as output:
            shutil.copyfileobj(file_item.file, output)

        return {
            "path": upload_path,
            "temp_dir": temp_dir,
            "filename": filename,
            "material": _field_value(form, "material", "Steel"),
            "density": _field_float(form, "density", 0.00785),
        }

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


INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>3D Analyser CSV</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f7f9;
      --panel: #ffffff;
      --text: #17202a;
      --muted: #607080;
      --line: #d7dde5;
      --accent: #176b5b;
      --accent-strong: #0f5145;
      --danger: #b3261e;
      --shadow: 0 16px 36px rgba(24, 36, 48, 0.12);
    }

    * {
      box-sizing: border-box;
    }

    body {
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--text);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }

    main {
      width: min(1180px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 32px 0;
    }

    header {
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: end;
      margin-bottom: 20px;
    }

    h1 {
      margin: 0;
      font-size: 28px;
      line-height: 1.15;
      font-weight: 720;
    }

    .status {
      min-height: 22px;
      color: var(--muted);
      font-size: 14px;
      text-align: right;
    }

    .status.error {
      color: var(--danger);
    }

    .surface {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
    }

    form {
      display: grid;
      grid-template-columns: minmax(220px, 1fr) 150px 170px auto;
      gap: 12px;
      align-items: end;
      padding: 16px;
      margin-bottom: 16px;
    }

    label {
      display: grid;
      gap: 7px;
      color: var(--muted);
      font-size: 13px;
      font-weight: 650;
    }

    input {
      width: 100%;
      height: 42px;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 0 11px;
      color: var(--text);
      background: #fff;
      font: inherit;
    }

    input[type="file"] {
      padding: 8px 10px;
    }

    button,
    .download {
      height: 42px;
      border: 0;
      border-radius: 6px;
      padding: 0 16px;
      background: var(--accent);
      color: #fff;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      text-decoration: none;
      white-space: nowrap;
    }

    button:hover,
    .download:hover {
      background: var(--accent-strong);
    }

    button:disabled {
      opacity: 0.6;
      cursor: wait;
    }

    .result-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 12px 16px;
      border-bottom: 1px solid var(--line);
    }

    .result-title {
      font-weight: 720;
    }

    .result-meta {
      color: var(--muted);
      font-size: 13px;
    }

    .table-wrap {
      overflow: auto;
      max-height: calc(100vh - 235px);
    }

    table {
      width: 100%;
      border-collapse: collapse;
      min-width: 980px;
      font-size: 13px;
    }

    th,
    td {
      border-bottom: 1px solid var(--line);
      padding: 9px 10px;
      text-align: left;
      vertical-align: top;
    }

    th {
      position: sticky;
      top: 0;
      z-index: 1;
      background: #eef2f5;
      color: #25313f;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0;
    }

    tr:hover td {
      background: #f8fafb;
    }

    .empty {
      padding: 42px 16px;
      color: var(--muted);
      text-align: center;
    }

    @media (max-width: 820px) {
      header {
        display: block;
      }

      .status {
        margin-top: 8px;
        text-align: left;
      }

      form {
        grid-template-columns: 1fr;
      }

      main {
        width: min(100vw - 20px, 1180px);
        padding: 18px 0;
      }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>3D Model CSV Analyser</h1>
      <div id="status" class="status">Choose a model file to begin.</div>
    </header>

    <form id="uploadForm" class="surface">
      <label>
        Model file
        <input id="model" name="model" type="file" accept=".step,.stp,.iges,.igs,.obj,.stl,.ply,.gltf,.glb" required>
      </label>
      <label>
        Material
        <input name="material" value="Steel">
      </label>
      <label>
        Density g/mm3
        <input name="density" type="number" value="0.00785" step="0.00001" min="0">
      </label>
      <button id="processButton" type="submit">Process</button>
    </form>

    <section class="surface">
      <div class="result-bar">
        <div>
          <div class="result-title">CSV Output</div>
          <div id="meta" class="result-meta">No file processed yet.</div>
        </div>
        <a id="download" class="download" href="#" download="analysis.csv" hidden>Download CSV</a>
      </div>
      <div id="result" class="table-wrap">
        <div class="empty">Processed CSV rows will appear here.</div>
      </div>
    </section>
  </main>

  <script>
    const form = document.querySelector("#uploadForm");
    const statusEl = document.querySelector("#status");
    const resultEl = document.querySelector("#result");
    const metaEl = document.querySelector("#meta");
    const downloadEl = document.querySelector("#download");
    const processButton = document.querySelector("#processButton");
    let downloadUrl = null;

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const file = data.get("model");
      if (!file || !file.name) {
        setStatus("Choose a model file first.", true);
        return;
      }

      setStatus("Processing " + file.name + "...");
      processButton.disabled = true;
      downloadEl.hidden = true;
      metaEl.textContent = "Working...";

      try {
        const response = await fetch("/api/analyze", { method: "POST", body: data });
        const payload = await response.json();
        if (!response.ok) {
          throw new Error(payload.error || "Processing failed.");
        }
        renderCsv(payload.csv);
        prepareDownload(payload.csv, payload.csv_filename);
        setStatus("Done.");
        metaEl.textContent = payload.filename + " converted to " + payload.csv_filename;
      } catch (error) {
        setStatus(error.message, true);
        resultEl.innerHTML = '<div class="empty">No CSV generated.</div>';
        metaEl.textContent = "Processing failed.";
      } finally {
        processButton.disabled = false;
      }
    });

    function setStatus(message, isError = false) {
      statusEl.textContent = message;
      statusEl.classList.toggle("error", isError);
    }

    function renderCsv(csvText) {
      const rows = parseCsv(csvText);
      if (!rows.length) {
        resultEl.innerHTML = '<div class="empty">CSV is empty.</div>';
        return;
      }
      const header = rows[0];
      const body = rows.slice(1);
      const table = document.createElement("table");
      const thead = document.createElement("thead");
      const headerRow = document.createElement("tr");
      header.forEach((cell) => {
        const th = document.createElement("th");
        th.textContent = cell;
        headerRow.appendChild(th);
      });
      thead.appendChild(headerRow);
      table.appendChild(thead);

      const tbody = document.createElement("tbody");
      body.forEach((row) => {
        const tr = document.createElement("tr");
        header.forEach((_, index) => {
          const td = document.createElement("td");
          td.textContent = row[index] || "";
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      resultEl.replaceChildren(table);
    }

    function prepareDownload(csvText, filename) {
      if (downloadUrl) {
        URL.revokeObjectURL(downloadUrl);
      }
      const blob = new Blob([csvText], { type: "text/csv;charset=utf-8" });
      downloadUrl = URL.createObjectURL(blob);
      downloadEl.href = downloadUrl;
      downloadEl.download = filename || "analysis.csv";
      downloadEl.hidden = false;
    }

    function parseCsv(text) {
      const rows = [];
      let row = [];
      let cell = "";
      let quoted = false;
      for (let index = 0; index < text.length; index += 1) {
        const char = text[index];
        const next = text[index + 1];
        if (quoted) {
          if (char === '"' && next === '"') {
            cell += '"';
            index += 1;
          } else if (char === '"') {
            quoted = false;
          } else {
            cell += char;
          }
        } else if (char === '"') {
          quoted = true;
        } else if (char === ",") {
          row.push(cell);
          cell = "";
        } else if (char === "\\n") {
          row.push(cell);
          rows.push(row);
          row = [];
          cell = "";
        } else if (char !== "\\r") {
          cell += char;
        }
      }
      if (cell || row.length) {
        row.push(cell);
        rows.push(row);
      }
      return rows;
    }
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
