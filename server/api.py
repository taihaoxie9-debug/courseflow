"""Thin HTTP routing layer around the service module."""
from __future__ import annotations

import json
import re
from typing import Any

from . import service
from .service import ApiError


def _int_param(query: dict[str, list[str]], name: str, default: int | None = None) -> int | None:
    raw = query.get(name, [None])[0]
    if raw in (None, ""):
        return default
    try:
        return int(raw)
    except ValueError:
        raise ApiError(400, f"Query parameter '{name}' must be an integer.")


def _bool_param(query: dict[str, list[str]], name: str) -> bool:
    return query.get(name, ["0"])[0] in ("1", "true", "yes", "on")


def dispatch(method: str, path: str, query: dict[str, list[str]], body: dict, token: str | None) -> tuple[int, dict, list[tuple[str, str]]]:
    headers: list[tuple[str, str]] = []

    if path == "/api/health":
        return 200, {"ok": True, "service": "courseflow", "version": "1.0.0"}, headers

    if path == "/api/auth/login" and method == "POST":
        user, new_token = service.login(str(body.get("username", "")), str(body.get("password", "")))
        headers.append(("Set-Cookie", f"{service.security.COOKIE_NAME}={new_token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=43200"))
        return 200, {"user": user}, headers

    if path == "/api/auth/demo" and method == "POST":
        user, new_token = service.demo_login(str(body.get("role", "")))
        headers.append(("Set-Cookie", f"{service.security.COOKIE_NAME}={new_token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=43200"))
        return 200, {"user": user}, headers

    if path == "/api/auth/logout" and method == "POST":
        service.logout(token)
        headers.append(("Set-Cookie", f"{service.security.COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"))
        return 200, {"ok": True}, headers

    # Everything below requires an authenticated session.
    user = service.session_user(token)

    if path == "/api/auth/me" and method == "GET":
        term = service.get_terms()
        current = next((t for t in term if t["status"] in ("registration", "active")), term[0] if term else None)
        return 200, {"user": user, "term": current}, headers

    if path == "/api/terms" and method == "GET":
        return 200, {"terms": service.get_terms()}, headers

    if path == "/api/dashboard" and method == "GET":
        if user["role"] != "student":
            raise ApiError(403, "The dashboard is available to student accounts.")
        return 200, service.dashboard(user["id"]), headers

    if path == "/api/catalog" and method == "GET":
        data = service.catalog(
            user["id"] if user["role"] == "student" else None,
            query.get("term", [None])[0],
            query.get("q", [""])[0],
            query.get("dept", [""])[0],
            _int_param(query, "day"),
            _bool_param(query, "open"),
            _int_param(query, "page", 1) or 1,
            _int_param(query, "page_size", 24) or 24,
        )
        return 200, data, headers

    m = re.fullmatch(r"/api/offerings/(\d+)", path)
    if m and method == "GET":
        return 200, service.offering_detail(user["id"], int(m.group(1))), headers

    if path == "/api/enroll" and method == "POST":
        if user["role"] != "student":
            raise ApiError(403, "Only students can register.")
        offering_id = int(body.get("offering_id", 0))
        if not offering_id:
            raise ApiError(400, "offering_id is required.")
        return 200, service.register(user["id"], offering_id), headers

    if path == "/api/drop" and method == "POST":
        if user["role"] != "student":
            raise ApiError(403, "Only students can drop sections.")
        offering_id = int(body.get("offering_id", 0))
        if not offering_id:
            raise ApiError(400, "offering_id is required.")
        return 200, service.drop(user["id"], offering_id), headers

    if path == "/api/schedule" and method == "GET":
        return 200, service.schedule(user["id"], query.get("term", [None])[0]), headers

    if path == "/api/transcript" and method == "GET":
        if user["role"] != "student":
            raise ApiError(403, "Transcripts are available to student accounts.")
        return 200, service.transcript(user["id"]), headers

    if path == "/api/instructor" and method == "GET":
        if user["role"] != "instructor":
            raise ApiError(403, "Instructor workspace is restricted.")
        return 200, service.instructor_workspace(user["id"]), headers

    if path == "/api/admin/overview" and method == "GET":
        if user["role"] != "admin":
            raise ApiError(403, "Registrar analytics are restricted.")
        return 200, service.admin_overview(), headers

    if path == "/api/admin/offerings" and method == "GET":
        if user["role"] != "admin":
            raise ApiError(403, "Registrar tools are restricted.")
        return 200, service.admin_offerings(
            query.get("term", [None])[0],
            query.get("q", [""])[0],
            _int_param(query, "page", 1) or 1,
            _int_param(query, "page_size", 18) or 18,
        ), headers

    m = re.fullmatch(r"/api/admin/offerings/(\d+)", path)
    if m and method == "PATCH":
        if user["role"] != "admin":
            raise ApiError(403, "Registrar tools are restricted.")
        capacity = body.get("capacity")
        return 200, service.update_offering(
            user["id"], int(m.group(1)),
            int(capacity) if capacity not in (None, "") else None,
            body.get("status"),
            body.get("room"),
        ), headers

    if path == "/api/admin/audit" and method == "GET":
        if user["role"] != "admin":
            raise ApiError(403, "Audit log is restricted.")
        return 200, service.audit_log(_int_param(query, "limit", 40) or 40, _bool_param(query, "login")), headers

    raise ApiError(404, "Endpoint not found.")
