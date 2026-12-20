"""``explorerlab``: serve the explorer, or check what it can reach."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from chainlab.config import default_config_path
from chainlab.errors import ChainlabError

from explorerlab import __version__
from explorerlab.app import ExplorerApp


def _app(args: argparse.Namespace) -> ExplorerApp:
    path = Path(args.config).expanduser() if args.config else default_config_path()
    return ExplorerApp(config_path=path)


def _serve(args: argparse.Namespace) -> int:
    from explorerlab.server import serve

    app = _app(args)
    serve(app, args.host, args.port, web_root=args.web_root)
    return 0


def _check(args: argparse.Namespace) -> int:
    app = _app(args)
    payload = app.networks_payload()
    if args.json:
        print(json.dumps(payload, indent=2))
        return 0
    print(f"{'network':<10} {'state':<6} {'height':>12}  {'endpoint':<28} fallback")
    for entry in payload["networks"]:
        status = entry["status"]
        state = status.get("state", "unknown")
        height = status.get("height")
        endpoint = status.get("endpoint") or (entry["endpoints"][0] if entry["endpoints"] else "")
        fallback = "yes" if status.get("fallback") else "no"
        shown = "" if height is None else str(height)
        print(f"{entry['chain']:<10} {state:<6} {shown:>12}  {endpoint:<28} {fallback}")
        if state != "ok" and status.get("error"):
            print(f"{'':<10} {status['error']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="explorerlab",
        description="A trustless multi-chain block explorer: your nodes, no explorer API.",
    )
    parser.add_argument("--version", action="version", version=f"explorerlab {__version__}")
    sub = parser.add_subparsers(dest="command")

    serve_parser = sub.add_parser("serve", help="serve the explorer and its API")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8090)
    serve_parser.add_argument("--config", default=None)
    serve_parser.add_argument("--web-root", default=None)
    serve_parser.set_defaults(func=_serve)

    check_parser = sub.add_parser("check", help="ask every configured node for its height")
    check_parser.add_argument("--config", default=None)
    check_parser.add_argument("--json", action="store_true")
    check_parser.set_defaults(func=_check)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    try:
        return int(args.func(args))
    except ChainlabError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
