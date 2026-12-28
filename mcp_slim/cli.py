"""Command-line audit, offline comparison, and local stdio service."""

import argparse
from pathlib import Path
import re
import sys

from . import __version__
from .audit import audit_snapshot, compact_bytes, compare_catalog, load_json, snapshot_tools, write_new
from .client import ClientError, MAX_MESSAGE_BYTES
from .gateway import Gateway, load_config


def serve(gateway):
    while True:
        raw = sys.stdin.buffer.readline(MAX_MESSAGE_BYTES + 1)
        if not raw:
            return 0
        if len(raw) > MAX_MESSAGE_BYTES:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Message exceeds 8 MiB"}}
        else:
            try:
                message = load_json(raw.decode("utf-8"))
            except (ValueError, UnicodeError):
                response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid UTF-8 JSON"}}
            else:
                response = gateway.handle(message)
        if response is not None:
            sys.stdout.buffer.write(compact_bytes(response) + b"\n")
            sys.stdout.buffer.flush()
        if len(raw) > MAX_MESSAGE_BYTES:
            return 3


def parser():
    result = argparse.ArgumentParser(prog="mcp-slim", description="Audit saved tool catalogs or wrap trusted local MCP stdio backends.")
    result.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = result.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit", help="Measure saved tools/list JSON; never execute tools")
    audit.add_argument("snapshot", type=Path)
    audit.add_argument("--out", type=Path, help="Create a new JSON report; never overwrite")
    compare = commands.add_parser("compare", help="Offline payload accounting for one discovery + call; no billing claim")
    compare.add_argument("snapshot", type=Path)
    compare.add_argument("--query", required=True)
    compare.add_argument("--call", required=True, help="Namespaced ID, e.g. demo/sum_numbers; never executed")
    compare.add_argument("--namespace", default="demo", help="Namespace assigned to every snapshot tool (default: demo)")
    compare.add_argument("--limit", type=int, default=5)
    compare.add_argument("--arguments-json", default="{}", help="Object arguments used only to measure call envelopes")
    compare.add_argument("--out", type=Path)
    wrap = commands.add_parser("wrap", help="Serve exactly discover_tools and call_tool over stdio")
    wrap.add_argument("--config", required=True, type=Path)
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "wrap":
            config = load_config(args.config)
            with Gateway(config) as gateway:
                return serve(gateway)
        raw = args.snapshot.read_bytes()
        report = audit_snapshot(raw)
        if args.command == "compare":
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", args.namespace) or not 1 <= args.limit <= 20:
                raise ValueError("namespace must be a server ID; limit must be 1..20")
            arguments = load_json(args.arguments_json)
            if not isinstance(arguments, dict):
                raise ValueError("--arguments-json must contain an object")
            tools = snapshot_tools(raw)
            catalog = {f"{args.namespace}/{tool['name']}": tool for tool in tools}
            gateway = Gateway({"servers": []})
            gateway.catalog = catalog
            data = gateway.discover(args.query, args.limit)["structuredContent"]
            if args.call not in {tool["id"] for tool in data["tools"]}:
                raise ValueError("--call must be among this query's returned tools; narrow query or increase limit")
            report.update(compare_catalog(tools, data["tools"], args.query, args.limit, args.call, arguments, data["matched_count"]))
        if args.out is not None:
            write_new(args.out, report)
        else:
            sys.stdout.buffer.write(compact_bytes(report) + b"\n")
        return 0
    except ClientError as exc:
        print(f"mcp-slim: backend failure: {exc}", file=sys.stderr)
        return 3
    except (OSError, ValueError, UnicodeError, RecursionError) as exc:
        print(f"mcp-slim: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
