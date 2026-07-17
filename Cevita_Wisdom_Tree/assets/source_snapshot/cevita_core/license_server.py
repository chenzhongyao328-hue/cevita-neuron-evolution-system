from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__
from .config import CevitaPaths
from .licensing import (
    commercial_activate_customer_license,
    commercial_activate_license,
    commercial_customer_status,
    commercial_customer_upsert,
    commercial_order_create,
    commercial_order_renew,
    commercial_order_status,
    commercial_payment_record,
    export_revocations,
    issue_license,
    issuer_status,
    revoke_license,
)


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
    payload = json.loads(raw) if raw.strip() else {}
    if not isinstance(payload, dict):
        raise ValueError("request JSON must be an object")
    return payload


def _first(query: dict[str, list[str]], name: str, default: str = "") -> str:
    values = query.get(name)
    return values[0] if values else default


class CevitaLicenseServerHandler(BaseHTTPRequestHandler):
    server_version = "cevita-license-server/0.1"

    def log_message(self, format: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    @property
    def paths(self) -> CevitaPaths:
        return self.server.cevita_paths  # type: ignore[attr-defined]

    @property
    def private_key_file(self) -> str:
        return self.server.private_key_file  # type: ignore[attr-defined]

    @property
    def issuer_token(self) -> str:
        return self.server.issuer_token  # type: ignore[attr-defined]

    @property
    def update_manifest_file(self) -> str:
        return self.server.update_manifest_file  # type: ignore[attr-defined]

    def _authorized(self) -> bool:
        token = self.issuer_token
        if not token:
            return False
        return self.headers.get("X-Cevita-Issuer-Token", "") == token

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        try:
            if parsed.path == "/health":
                _json_response(
                    self,
                    200,
                    {
                        "ok": True,
                        "server": "cevita-license-server",
                        "version": __version__,
                        "home": str(self.paths.home),
                    },
                )
                return
            if parsed.path == "/updates/latest":
                if not self.update_manifest_file:
                    _json_response(self, 404, {"ok": False, "error": "update_manifest_not_configured"})
                    return
                manifest_path = Path(self.update_manifest_file).expanduser()
                if not manifest_path.exists():
                    _json_response(self, 404, {"ok": False, "error": "update_manifest_not_found", "path": str(manifest_path)})
                    return
                manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
                if not isinstance(manifest, dict):
                    _json_response(self, 500, {"ok": False, "error": "update_manifest_must_be_object"})
                    return
                _json_response(self, 200, manifest)
                return
            if parsed.path == "/revocations":
                _json_response(self, 200, export_revocations(self.paths))
                return
            if parsed.path == "/issuer/status":
                if not self._authorized():
                    _json_response(self, 401, {"ok": False, "error": "unauthorized"})
                    return
                _json_response(self, 200, issuer_status(self.paths, customer=_first(query, "customer") or None))
                return
            if parsed.path in {"/commercial/orders", "/commercial/order"}:
                if not self._authorized():
                    _json_response(self, 401, {"ok": False, "error": "unauthorized"})
                    return
                _json_response(
                    self,
                    200,
                    commercial_order_status(
                        self.paths,
                        order_id=_first(query, "order_id") or None,
                        customer=_first(query, "customer") or None,
                    ),
                )
                return
            if parsed.path in {"/commercial/customers", "/commercial/customer"}:
                if not self._authorized():
                    _json_response(self, 401, {"ok": False, "error": "unauthorized"})
                    return
                _json_response(
                    self,
                    200,
                    commercial_customer_status(
                        self.paths,
                        customer_id=_first(query, "customer_id"),
                        email=_first(query, "email"),
                    ),
                )
                return
            _json_response(self, 404, {"ok": False, "error": f"unknown endpoint: {parsed.path}"})
        except Exception as exc:
            _json_response(self, 500, {"ok": False, "error": str(exc)})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/commercial/activation/activate":
                payload = _read_json(self)
                forbidden = sorted(set(payload) & {"features", "expires_at", "license_id", "out"})
                if forbidden:
                    _json_response(
                        self,
                        400,
                        {"ok": False, "error": "customer_activation_fields_not_allowed", "fields": forbidden},
                    )
                    return
                activation_request = payload.get("activation_request")
                if not isinstance(activation_request, dict):
                    _json_response(self, 400, {"ok": False, "error": "activation_request object is required"})
                    return
                result = commercial_activate_customer_license(
                    self.paths,
                    order_id=str(payload["order_id"]),
                    activation_key=str(payload["activation_key"]),
                    activation_request_source=json.dumps(activation_request, ensure_ascii=False),
                    private_key_file=self.private_key_file,
                )
                _json_response(self, 200 if result.get("ok") else 409, result)
                return
            if not self._authorized():
                _json_response(self, 401, {"ok": False, "error": "unauthorized"})
                return
            payload = _read_json(self)
            if parsed.path == "/activation/issue":
                activation_request = payload.get("activation_request")
                if not isinstance(activation_request, dict):
                    _json_response(self, 400, {"ok": False, "error": "activation_request object is required"})
                    return
                result = issue_license(
                    self.paths,
                    customer=str(payload.get("customer") or activation_request.get("customer") or ""),
                    license_id=str(payload["license_id"]),
                    plan=str(payload.get("plan") or activation_request.get("requested_plan") or "tester"),
                    expires_at=payload.get("expires_at"),
                    features=[str(item) for item in payload.get("features", ["core", "memory", "quality-gate", "learning-vault"])],
                    max_machines=int(payload.get("max_machines", 1)),
                    private_key_file=self.private_key_file,
                    activation_request_source=json.dumps(activation_request, ensure_ascii=False),
                    write=False,
                )
                _json_response(self, 200 if result.get("ok") else 409, result)
                return
            if parsed.path == "/commercial/order/create":
                result = commercial_order_create(
                    self.paths,
                    customer=str(payload["customer"]),
                    order_id=str(payload.get("order_id", "")),
                    customer_id=str(payload.get("customer_id", "")),
                    plan=str(payload.get("plan", "commercial")),
                    seats=int(payload.get("seats", 1)),
                    email=str(payload.get("email", "")),
                    amount_due=float(payload.get("amount_due", 0) or 0),
                    currency=str(payload.get("currency", "USD")),
                    expires_at=payload.get("expires_at"),
                    features=[str(item) for item in payload.get("features", ["core", "memory", "quality-gate", "learning-vault", "life-kernel", "mcp"])],
                    payment_ref=str(payload.get("payment_ref", "")),
                    notes=str(payload.get("notes", "")),
                    status=str(payload.get("status", "active")),
                    activation_key=str(payload.get("activation_key", "")),
                )
                _json_response(self, 200 if result.get("ok") else 400, result)
                return
            if parsed.path == "/commercial/customer/upsert":
                result = commercial_customer_upsert(
                    self.paths,
                    customer_id=str(payload.get("customer_id", "")),
                    name=str(payload.get("name", "")),
                    email=str(payload.get("email", "")),
                    company=str(payload.get("company", "")),
                    phone=str(payload.get("phone", "")),
                    status=str(payload.get("status", "active")),
                    notes=str(payload.get("notes", "")),
                )
                _json_response(self, 200 if result.get("ok") else 400, result)
                return
            if parsed.path == "/commercial/payment/record":
                result = commercial_payment_record(
                    self.paths,
                    order_id=str(payload["order_id"]),
                    amount=float(payload["amount"]),
                    currency=str(payload.get("currency", "USD")),
                    provider=str(payload.get("provider", "manual")),
                    payment_ref=str(payload.get("payment_ref", "")),
                    status=str(payload.get("status", "paid")),
                    notes=str(payload.get("notes", "")),
                    received_at=payload.get("received_at"),
                )
                _json_response(self, 200 if result.get("ok") else 400, result)
                return
            if parsed.path == "/commercial/order/renew":
                result = commercial_order_renew(
                    self.paths,
                    order_id=str(payload["order_id"]),
                    seats=int(payload["seats"]) if "seats" in payload else None,
                    expires_at=payload.get("expires_at"),
                    status=str(payload.get("status", "active")),
                    notes=str(payload.get("notes", "")),
                )
                _json_response(self, 200 if result.get("ok") else 400, result)
                return
            if parsed.path == "/commercial/activation/issue":
                activation_request = payload.get("activation_request")
                if not isinstance(activation_request, dict):
                    _json_response(self, 400, {"ok": False, "error": "activation_request object is required"})
                    return
                result = commercial_activate_license(
                    self.paths,
                    order_id=str(payload["order_id"]),
                    activation_request_source=json.dumps(activation_request, ensure_ascii=False),
                    private_key_file=self.private_key_file,
                    license_id=str(payload.get("license_id", "")),
                    output_file=payload.get("out"),
                    expires_at=payload.get("expires_at"),
                    features=[str(item) for item in payload["features"]] if isinstance(payload.get("features"), list) else None,
                )
                _json_response(self, 200 if result.get("ok") else 409, result)
                return
            if parsed.path == "/license/revoke":
                result = revoke_license(
                    self.paths,
                    license_id=str(payload["license_id"]),
                    reason=str(payload.get("reason", "")),
                    actor=str(payload.get("actor", "license-server")),
                )
                _json_response(self, 200 if result.get("ok") else 400, result)
                return
            _json_response(self, 404, {"ok": False, "error": f"unknown endpoint: {parsed.path}"})
        except KeyError as exc:
            _json_response(self, 400, {"ok": False, "error": f"missing required field: {exc}"})
        except Exception as exc:
            _json_response(self, 500, {"ok": False, "error": str(exc)})


def serve_license_server(
    paths: CevitaPaths,
    *,
    private_key_file: str,
    host: str = "127.0.0.1",
    port: int = 8788,
    issuer_token: str = "",
    update_manifest_file: str = "",
    quiet: bool = False,
) -> None:
    if not issuer_token.strip():
        raise ValueError("issuer_token is required; refusing to expose Cevita issuer management endpoints without authentication")
    server = HTTPServer((host, port), CevitaLicenseServerHandler)
    server.cevita_paths = paths  # type: ignore[attr-defined]
    server.private_key_file = private_key_file  # type: ignore[attr-defined]
    server.issuer_token = issuer_token  # type: ignore[attr-defined]
    server.update_manifest_file = update_manifest_file  # type: ignore[attr-defined]
    server.quiet = quiet  # type: ignore[attr-defined]
    print(
        json.dumps(
            {
                "ok": True,
                "server": "cevita-license-server",
                "url": f"http://{host}:{server.server_port}",
                "home": str(paths.home),
                "token_required": bool(issuer_token),
                "update_manifest_file": update_manifest_file,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    server.serve_forever()
