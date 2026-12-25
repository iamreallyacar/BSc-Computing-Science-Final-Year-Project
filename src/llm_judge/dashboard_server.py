"""Local-only, read-only HTTP server for the LLM-as-a-Judge dashboard."""

from __future__ import annotations

import json
import mimetypes
import socket
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from llm_judge.dashboard_data import (
    DiscoveryResult,
    RunWarning,
    diff_runs,
    discover_runs,
    load_sample_index_with_warnings,
    query_pairs,
    serialize_run_detail,
    serialize_run_overview,
)
from llm_judge.schemas import PairwiseSample

STATIC_DIR = Path(__file__).resolve().parent / "static"
ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
MAX_CONCURRENT_REQUESTS = 32
SOCKET_TIMEOUT_SEC = 15.0
CSP_HEADER = "default-src 'self'; style-src 'self' 'unsafe-inline'"


def _dir_signature(base_dir: Path, pattern: str) -> tuple[tuple[str, int, int], ...] | None:
    if not base_dir.exists() or not base_dir.is_dir():
        return None
    sig: list[tuple[str, int, int]] = []
    try:
        for path in sorted(base_dir.glob(pattern)):
            try:
                st = path.stat()
                sig.append((str(path), st.st_mtime_ns, st.st_size))
            except OSError:
                continue
    except OSError:
        return None
    return tuple(sig)


def _results_signature(results_dir: Path) -> tuple[tuple[str, int, int], ...] | None:
    if not results_dir.exists() or not results_dir.is_dir():
        return None
    sig: list[tuple[str, int, int]] = []
    try:
        for entry in sorted(results_dir.iterdir(), key=lambda p: p.name):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            for fname in ("summary.json", "judgments.jsonl"):
                fpath = entry / fname
                try:
                    st = fpath.stat()
                    sig.append((f"{entry.name}/{fname}", st.st_mtime_ns, st.st_size))
                except OSError:
                    continue
    except OSError:
        return None
    return tuple(sig)


class DashboardState:
    """Read-only, mtime+size-cached state container for the dashboard HTTP server."""

    def __init__(self, results_dir: Path, data_dir: Path | None = None) -> None:
        self.results_dir = results_dir
        self.data_dir = data_dir if data_dir is not None else Path("data")
        self._lock = threading.Lock()
        self._runs_sig: tuple[tuple[str, int, int], ...] | None = None
        self._runs_cache: DiscoveryResult | None = None
        self._samples_sig: tuple[tuple[str, int, int], ...] | None = None
        self._samples_cache: tuple[dict[str, PairwiseSample], list[RunWarning]] | None = None

    def discover(self) -> DiscoveryResult:
        sig = _results_signature(self.results_dir)
        with self._lock:
            if self._runs_cache is not None and sig == self._runs_sig:
                return self._runs_cache
            fresh = discover_runs(self.results_dir)
            self._runs_sig = sig
            self._runs_cache = fresh
            return fresh

    def sample_index_with_warnings(self) -> tuple[dict[str, PairwiseSample], list[RunWarning]]:
        sig = _dir_signature(self.data_dir, "*.jsonl")
        with self._lock:
            if self._samples_cache is not None and sig == self._samples_sig:
                return self._samples_cache
            fresh = load_sample_index_with_warnings(self.data_dir)
            self._samples_sig = sig
            self._samples_cache = fresh
            return fresh

    def sample_index(self) -> dict[str, PairwiseSample]:
        idx, _ = self.sample_index_with_warnings()
        return idx


def _first_param(params: dict[str, list[str]], key: str, default: str = "") -> str:
    values = params.get(key)
    if not values:
        return default
    return values[0]


def _parse_positive_int(params: dict[str, list[str]], key: str, default: int) -> int:
    raw = _first_param(params, key, "")
    if not raw:
        return default
    try:
        val = int(raw)
    except ValueError as exc:
        raise ValueError(f"Query parameter '{key}' must be an integer, got {raw!r}.") from exc
    if val <= 0:
        raise ValueError(f"Query parameter '{key}' must be a positive integer, got {val}.")
    return val


def _extract_host_hostname(host_header: str | None) -> str | None:
    if not host_header:
        return None
    raw = host_header.strip()
    if raw.startswith("["):
        end = raw.find("]")
        if end == -1:
            return None
        return raw[1:end].lower()
    if ":" in raw:
        return raw.rsplit(":", 1)[0].lower()
    return raw.lower()


def make_handler(state: DashboardState) -> type[BaseHTTPRequestHandler]:
    class DashboardHandler(BaseHTTPRequestHandler):
        timeout = SOCKET_TIMEOUT_SEC

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Keep server output clean during CLI use and tests.
            return

        def _send_security_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP_HEADER)

        def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status.value)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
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
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(body)

        def _check_loopback_host(self) -> bool:
            host_header = self.headers.get("Host")
            if host_header is None:
                return True
            hostname = _extract_host_hostname(host_header)
            if hostname not in ALLOWED_LOOPBACK_HOSTS:
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"error": f"Forbidden Host header: {host_header!r}. Loopback hosts only."},
                )
                return False
            return True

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
            if not self._check_loopback_host():
                return
            try:
                self._handle_get()
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": f"Internal server error: {exc}"},
                )

        def _handle_get(self) -> None:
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
                _, data_warnings = state.sample_index_with_warnings()
                all_warnings = [w.to_dict() for w in discovery.warnings] + [
                    w.to_dict() for w in data_warnings
                ]
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "results_dir": str(discovery.results_dir),
                        "exists": discovery.exists,
                        "runs": [serialize_run_overview(r) for r in discovery.runs.values()],
                        "warnings": all_warnings,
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
                page = _parse_positive_int(params, "page", 1)
                page_size = _parse_positive_int(params, "page_size", 100)
                payload = diff_runs(
                    run_a,
                    run_b,
                    state.sample_index(),
                    only_differences=only_diff,
                    page=page,
                    page_size=page_size,
                )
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
                    page = _parse_positive_int(params, "page", 1)
                    page_size = _parse_positive_int(params, "page_size", 25)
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


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer with daemon threads and bounded concurrent handler threads."""

    daemon_threads = True

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._sem = threading.BoundedSemaphore(MAX_CONCURRENT_REQUESTS)
        super().__init__(*args, **kwargs)

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._sem.release()

    def process_request(self, request: Any, client_address: Any) -> None:
        self._sem.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            self._sem.release()
            raise


class BoundedThreadingHTTPServerV6(BoundedThreadingHTTPServer):
    address_family = socket.AF_INET6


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
    if not (0 <= port <= 65535):
        raise ValueError(f"Dashboard port must be between 0 and 65535, got: {port}")
    state = DashboardState(results_dir=results_dir, data_dir=data_dir)
    handler_cls = make_handler(state)
    server_cls = BoundedThreadingHTTPServerV6 if host == "::1" else BoundedThreadingHTTPServer
    return server_cls((host, port), handler_cls)


def serve_dashboard(
    results_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8501,
    data_dir: Path | None = None,
) -> None:
    server = create_dashboard_server(results_dir, host=host, port=port, data_dir=data_dir)
    actual_host, actual_port = server.server_address[:2]
    display_host = f"[{actual_host}]" if ":" in str(actual_host) else str(actual_host)
    print(f"LLM-as-a-Judge Dashboard running at http://{display_host}:{actual_port}")
    print(f"Reading results from: {results_dir.resolve()}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down dashboard.")
    finally:
        server.server_close()
