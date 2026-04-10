"""Readiness check command contract for Task 1 scaffold."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import create_app, startup_check


def _get_route_endpoints() -> tuple[object, object]:
    app = create_app()
    routes = {route.path: route for route in app.routes if hasattr(route, "path")}
    live_endpoint = routes["/health/live"].endpoint
    ready_endpoint = routes["/health/ready"].endpoint
    return live_endpoint, ready_endpoint


def main() -> int:
    try:
        startup_check()
        live_endpoint, ready_endpoint = _get_route_endpoints()
        live_body = live_endpoint()
        ready_body = ready_endpoint()
    except RuntimeError as exc:
        print(f"api-ready-check failed: {exc}", file=sys.stderr)
        return 1
    except HTTPException as exc:
        print(
            f"api-ready-check failed: /health/ready returned {exc.status_code} detail={exc.detail}",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:
        print(f"api-ready-check failed: {exc}", file=sys.stderr)
        return 1

    if live_body != {"status": "ok"}:
        print(
            f"api-ready-check failed: /health/live returned unexpected payload {live_body}",
            file=sys.stderr,
        )
        return 1

    if ready_body != {"status": "ready"}:
        print(
            "api-ready-check failed: /health/ready returned unexpected payload "
            f"{ready_body}",
            file=sys.stderr,
        )
        return 1

    print(
        "api-ready-check passed: "
        "endpoints /health/live and /health/ready returned HTTP 200"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
