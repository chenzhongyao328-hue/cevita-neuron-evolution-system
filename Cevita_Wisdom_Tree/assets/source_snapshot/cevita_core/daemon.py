from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__
from .cleanup import audit_cleanup, run_cleanup
from .config import CevitaPaths
from .context import build_startup_pack
from .graph_export import export_neuron_graph
from .learning import learn_correction
from .licensing import enforce_license
from .permissions import preflight
from .privacy import privacy_status
from .memory_tree import export_memory_tree
from .mini_model import assess_task, mini_model_status, run_idle_evolution_cycle, update_mini_model
from .resident import resident_status, resident_tick
from .self_check import run_self_check
from .store import MemoryRecord, CevitaStore


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def _read_json(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0") or 0)
    if length <= 0:
        return {}
    raw = handler.rfile.read(length).decode("utf-8")
    return json.loads(raw) if raw.strip() else {}


def _first(query: dict[str, list[str]], name: str, default: str = "") -> str:
    values = query.get(name)
    return values[0] if values else default


class CevitaDaemonHandler(BaseHTTPRequestHandler):
    server_version = "cevita-daemon/0.1"

    def log_message(self, format: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    @property
    def paths(self) -> CevitaPaths:
        return self.server.cevita_paths  # type: ignore[attr-defined]

    @property
    def project_root(self) -> str | None:
        return self.server.project_root  # type: ignore[attr-defined]

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        try:
            if parsed.path == "/health":
                store = CevitaStore(self.paths)
                store.init()
                _json_response(
                    self,
                    200,
                    {
                        "ok": True,
                        "server": "cevita-daemon",
                        "version": __version__,
                        "home": str(self.paths.home),
                    },
                )
                return

            if parsed.path == "/startup":
                pack = build_startup_pack(
                    self.paths,
                    project=_first(query, "project") or None,
                    task_text=_first(query, "task"),
                    cwd=_first(query, "cwd") or self.project_root,
                )
                _json_response(self, 200, {"ok": True, "startup_context": pack})
                return

            if parsed.path == "/self-check":
                report = run_self_check(self.paths, project_root=self.project_root, write_report=True)
                _json_response(self, 200, report)
                return

            if parsed.path == "/cleanup/audit":
                report = audit_cleanup(
                    self.paths,
                    project_root=self.project_root,
                    archive_root=_first(query, "archive_root") or None,
                    min_age_days=float(_first(query, "min_age_days", "0") or 0),
                    include_system_temp=_first(query, "include_system_temp") == "1",
                    include_heavy_dev=_first(query, "include_heavy_dev") == "1",
                    include_c_drive_steward=_first(query, "include_c_drive_steward", "1") != "0",
                    min_c_drive_free_gb=float(_first(query, "min_c_drive_free_gb", "20") or 20),
                    write_report=True,
                )
                _json_response(self, 200, report)
                return

            if parsed.path == "/privacy/status":
                _json_response(self, 200, privacy_status(self.paths))
                return

            if parsed.path == "/resident/status":
                _json_response(self, 200, resident_status(self.paths))
                return

            if parsed.path == "/mini-model/status":
                _json_response(self, 200, mini_model_status(self.paths))
                return

            if parsed.path == "/memory-tree":
                result = export_memory_tree(
                    self.paths,
                    output_path=_first(query, "output_path") or None,
                    limit=int(_first(query, "limit", "240") or 240),
                )
                _json_response(self, 200, result)
                return

            _json_response(self, 404, {"ok": False, "error": f"unknown endpoint: {parsed.path}"})
        except Exception as exc:
            _json_response(self, 500, {"ok": False, "error": str(exc)})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            payload = _read_json(self)
            store = CevitaStore(self.paths)
            store.init()

            if parsed.path == "/memory/search":
                rows = store.search_memory(
                    query=str(payload.get("query", "")),
                    project=payload.get("project"),
                    limit=int(payload.get("limit", 10)),
                    type_=payload.get("type"),
                )
                _json_response(self, 200, {"ok": True, "results": [dict(row) for row in rows]})
                return

            if parsed.path == "/memory/add":
                memory_id = store.add_memory(
                    MemoryRecord(
                        type=str(payload.get("type", "note")),
                        project=str(payload.get("project", "global")),
                        text=str(payload["text"]),
                        source=str(payload.get("source", "daemon")),
                        confidence=float(payload.get("confidence", 0.8)),
                    )
                )
                _json_response(self, 200, {"ok": True, "memory_id": memory_id})
                return

            if parsed.path == "/permission/preflight":
                result = preflight(
                    [str(action) for action in payload.get("actions", [])],
                    paths=[str(path) for path in payload.get("paths", [])],
                    cevita_paths=self.paths,
                )
                _json_response(self, 200, {"ok": True, "preflight": result.__dict__})
                return

            if parsed.path == "/learn-correction":
                result = learn_correction(
                    store,
                    project=str(payload.get("project", "global")),
                    problem=str(payload["problem"]),
                    chairman_correction=str(payload["chairman_correction"]),
                    new_rule=str(payload["new_rule"]),
                    source=str(payload.get("source", "daemon")),
                )
                _json_response(self, 200, {"ok": True, **result})
                return

            if parsed.path == "/neuron-graph/export":
                result = export_neuron_graph(
                    self.paths,
                    project=payload.get("project"),
                    limit=int(payload.get("limit", 40)),
                    output_path=payload.get("output_path"),
                )
                _json_response(self, 200, {"ok": True, **result})
                return

            if parsed.path == "/memory-tree/export":
                result = export_memory_tree(
                    self.paths,
                    output_path=payload.get("output_path"),
                    limit=int(payload.get("limit", 240)),
                )
                _json_response(self, 200, result)
                return

            if parsed.path == "/resident/tick":
                result = resident_tick(
                    self.paths,
                    roots=[str(root) for root in payload.get("roots", [])],
                    write_memory=bool(payload.get("write_memory", True)),
                    export_tree=bool(payload.get("export_tree", True)),
                )
                _json_response(self, 200, result)
                return

            if parsed.path == "/mini-model/update":
                result = update_mini_model(
                    self.paths,
                    project=str(payload.get("project", "cevita") or "cevita"),
                    project_root=str(payload.get("project_root", "") or "") or self.project_root,
                    reason=str(payload.get("reason", "daemon") or "daemon"),
                    write_report=bool(payload.get("write_report", True)),
                    write_memory=bool(payload.get("write_memory", True)),
                )
                _json_response(self, 200, result)
                return

            if parsed.path == "/task/self-check":
                task = str(payload.get("task", "") or "").strip()
                if not task:
                    _json_response(self, 400, {"ok": False, "error": "task is required"})
                    return
                result = assess_task(
                    self.paths,
                    task=task,
                    project=str(payload.get("project", "global") or "global"),
                    limit=int(payload.get("limit", 8) or 8),
                )
                _json_response(self, 200, result)
                return

            if parsed.path == "/idle-evolution/cycle":
                roots = payload.get("roots", [])
                if roots and not isinstance(roots, list):
                    _json_response(self, 400, {"ok": False, "error": "roots must be a string array"})
                    return
                result = run_idle_evolution_cycle(
                    self.paths,
                    project=str(payload.get("project", "cevita") or "cevita"),
                    project_root=str(payload.get("project_root", "") or "") or self.project_root,
                    roots=[str(root) for root in roots],
                    execute=bool(payload.get("execute", True)),
                    force=bool(payload.get("force", False)),
                    learning_limit=int(payload.get("learning_limit", 2) or 2),
                    write_report=bool(payload.get("write_report", True)),
                )
                _json_response(self, 200, result)
                return

            if parsed.path == "/cleanup/run":
                result = run_cleanup(
                    self.paths,
                    project_root=self.project_root,
                    archive_root=payload.get("archive_root"),
                    min_age_days=float(payload.get("min_age_days", 0)),
                    include_system_temp=bool(payload.get("include_system_temp", False)),
                    include_heavy_dev=bool(payload.get("include_heavy_dev", False)),
                    include_c_drive_steward=bool(payload.get("include_c_drive_steward", True)),
                    min_c_drive_free_gb=float(payload.get("min_c_drive_free_gb", 20.0)),
                    execute=bool(payload.get("execute", False)),
                    move_generated=bool(payload.get("move_generated", False)),
                )
                _json_response(self, 200, result)
                return

            _json_response(self, 404, {"ok": False, "error": f"unknown endpoint: {parsed.path}"})
        except KeyError as exc:
            _json_response(self, 400, {"ok": False, "error": f"missing required field: {exc}"})
        except Exception as exc:
            _json_response(self, 500, {"ok": False, "error": str(exc)})


def serve(
    paths: CevitaPaths,
    host: str = "127.0.0.1",
    port: int = 8765,
    project_root: str | None = None,
    quiet: bool = False,
    resident: bool = False,
    resident_interval_seconds: int = 900,
) -> None:
    gate = enforce_license(paths)
    if gate.get("blocked"):
        raise PermissionError(f"Cevita license gate blocked daemon startup: {gate.get('reason')}")
    CevitaStore(paths).init()
    server = ThreadingHTTPServer((host, port), CevitaDaemonHandler)
    server.cevita_paths = paths  # type: ignore[attr-defined]
    server.project_root = str(Path(project_root).expanduser().resolve()) if project_root else None  # type: ignore[attr-defined]
    server.quiet = quiet  # type: ignore[attr-defined]
    print(
        json.dumps(
            {
                "ok": True,
                "server": "cevita-daemon",
                "url": f"http://{host}:{server.server_port}",
                "home": str(paths.home),
                "project_root": server.project_root,  # type: ignore[attr-defined]
                "resident": resident,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    if resident:
        def loop() -> None:
            while True:
                try:
                    resident_tick(
                        paths,
                        roots=[project_root] if project_root else [],
                        source="daemon-resident",
                        write_memory=True,
                        export_tree=True,
                    )
                except Exception as exc:  # noqa: BLE001
                    if not quiet:
                        print(f"Cevita resident tick failed: {exc}", flush=True)
                threading.Event().wait(max(60, int(resident_interval_seconds)))

        threading.Thread(target=loop, name="cevita-resident", daemon=True).start()
    server.serve_forever()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="cevita-daemon")
    parser.add_argument("--home")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--project-root")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--resident", action="store_true")
    parser.add_argument("--resident-interval-seconds", type=int, default=900)
    args = parser.parse_args(argv)
    serve(
        CevitaPaths.from_home(args.home),
        host=args.host,
        port=args.port,
        project_root=args.project_root,
        quiet=args.quiet,
        resident=args.resident,
        resident_interval_seconds=args.resident_interval_seconds,
    )


if __name__ == "__main__":
    main()

