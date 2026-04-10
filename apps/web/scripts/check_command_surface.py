"""Bootstrap placeholder command target for Web-side Make aliases."""

from __future__ import annotations

import sys


ALLOWED = {
    "lint",
    "typecheck",
    "e2e",
}


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python apps/web/scripts/check_command_surface.py <target>")
        return 1

    target = sys.argv[1]
    if target not in ALLOWED:
        print(f"unknown target '{target}'")
        return 1

    print(f"web scaffold command '{target}' is wired.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
