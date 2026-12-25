"""Local-only, read-only HTTP server for the LLM-as-a-Judge dashboard."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from llm_judge.dashboard_data import (
    diff_runs,
    discover_runs,
    load_sample_index,
    query_pairs,
    serialize_run_detail,
    serialize_run_overview,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class DashboardState:
    """Read-only state container for the dashboard HTTP server."""

    def __init__(self, results_dir: Path, data_dir: Path | None = None) -> None:
        self.results_dir = results_dir
        self.data_dir = data_dir if data_dir is not None else Path("data")

    def discover(self):
        return discover_runs(self.results_dir)

    def sample_index(self):
        return load_sample_index(self.data_dir)


def _first_param(params: dict[str, list[str]], key: str, default: str = "") -> str:
    values = params.get(key)
    if not values:
        return default
    return values[0]


def _int_param(params: dict[str, list[str]], key: str, default: int) -> int:
    raw = _first_param(params, key, "")
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def make_handler(state: DashboardState) -> type[BaseHTTPRequestHandler]:
    class DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Keep server output clean during CLI use and tests.
            return

        def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status.value)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, path: Path) -> None:
            if not path.exists() or not path.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Static asset not found"})
                return
            content_type, _ = mimetypes.guess_type(str(path))
            if content_type is None:
                content_type = "application/octet-stream"
            if content_type.startswith("text/") or content_type == "application/javascript":
                content_type = f"{content_type}; charset=utf-8"
            body = path.read_bytes()
            self.send_response(HTTPStatus.OK.value)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _reject_mutation(self) -> None:
            self._send_json(
                HTTPStatus.METHOD_NOT_ALLOWED,
                {"error": "Dashboard is strictly read-only; only GET requests are allowed."},
            )

        def do_POST(self) -> None:  # noqa: N802
            self._reject_mutation()

        def do_PUT(self) -> None:  # noqa: N802
            self._reject_mutation()

        def do_PATCH(self) -> None:  # noqa: N802
            self._reject_mutation()

        def do_DELETE(self) -> None:  # noqa: N802
            self._reject_mutation()

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            params = parse_qs(parsed.query)

            if path == "/" or path == "/index.html":
                self._send_file(STATIC_DIR / "index.html")
                return

            if path.startswith("/static/"):
                rel = unquote(path[len("/static/") :])
                if ".." in rel or rel.startswith("/"):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid static path"})
                    return
                self._send_file(STATIC_DIR / rel)
                return

            if path == "/api/runs":
                discovery = state.discover()
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "results_dir": str(discovery.results_dir),
                        "exists": discovery.exists,
                        "runs": [serialize_run_overview(r) for r in discovery.runs.values()],
                        "warnings": [w.to_dict() for w in discovery.warnings],
                    },
                )
                return

            if path == "/api/diff":
                run_a_id = _first_param(params, "run_a")
                run_b_id = _first_param(params, "run_b")
                if not run_a_id or not run_b_id:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Both 'run_a' and 'run_b' query parameters are required."},
                    )
                    return
                discovery = state.discover()
                run_a = discovery.runs.get(run_a_id)
                run_b = discovery.runs.get(run_b_id)
                if run_a is None or run_b is None:
                    missing = [rid for rid, r in ((run_a_id, run_a), (run_b_id, run_b)) if r is None]
                    self._send_json(
                        HTTPStatus.NOT_FOUND,
                        {"error": f"Run(s) not found: {', '.join(missing)}"},
                    )
                    return
                only_diff = _first_param(params, "only_differences", "false").lower() in (
                    "1",
                    "true",
                    "yes",
                )
                payload = diff_runs(run_a, run_b, state.sample_index(), only_differences=only_diff)
                self._send_json(HTTPStatus.OK, payload)
                return

            if path.startswith("/api/runs/"):
                rest = path[len("/api/runs/") :].strip("/")
                parts = [unquote(p) for p in rest.split("/") if p]
                if len(parts) == 1:
                    run_id = parts[0]
                    discovery = state.discover()
                    run = discovery.runs.get(run_id)
                    if run is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Run not found: {run_id}"})
                        return
                    self._send_json(HTTPStatus.OK, serialize_run_detail(run))
                    return
                if len(parts) == 2 and parts[1] == "pairs":
                    run_id = parts[0]
                    discovery = state.discover()
                    run = discovery.runs.get(run_id)
                    if run is None:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Run not found: {run_id}"})
                        return
                    filter_mode = _first_param(params, "filter", "all")
                    category = _first_param(params, "category") or None
                    pref_strength = _first_param(params, "preference_strength") or None
                    search = _first_param(params, "search") or None
                    page = _int_param(params, "page", 1)
                    page_size = _int_param(params, "page_size", 25)
                    payload = query_pairs(
                        run,
                        state.sample_index(),
                        filter_mode=filter_mode,
                        category=category,
                        preference_strength=pref_strength,
                        search=search,
                        page=page,
                        page_size=page_size,
                    )
                    self._send_json(HTTPStatus.OK, payload)
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})

    return DashboardHandler


def create_dashboard_server(
    results_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8501,
    data_dir: Path | None = None,
) -> ThreadingHTTPServer:
    if host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Dashboard host must be a local loopback address ({', '.join(sorted(ALLOWED_LOOPBACK_HOSTS))}), got: {host}"
        )
    state = DashboardState(results_dir=results_dir, data_dir=data_dir)
    handler_cls = make_handler(state)
    return ThreadingHTTPServer((host, port), handler_cls)


def serve_dashboard(
    results_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8501,
    data_dir: Path | None = None,
) -> None:
    server = create_dashboard_server(results_dir, host=host, port=port, data_dir=data_dir)
    actual_host, actual_port = server.server_address[:2]
    print(f"LLM-as-a-Judge Dashboard running at http://{actual_host}:{actual_port}")
    print(f"Reading results from: {results_dir.resolve()}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down dashboard.")
    finally:
        server.server_close()
