"""Synthetic 200-tool stdio service, with 25 tools per page. Not a benchmark."""

import json
import sys


TOOLS = [
    {"name": "sum_numbers", "description": "Sum numbers: add two integers in a deterministic local demo.", "inputSchema": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"], "additionalProperties": False}},
    {"name": "echo", "description": "Return the supplied text in a deterministic local demo.", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"], "additionalProperties": False}},
] + [
    {"name": f"synthetic_{index:03d}", "description": f"Synthetic catalog entry {index:03d}; returns its index and supplied value. This is test data, not a real service capability.", "inputSchema": {"type": "object", "properties": {"value": {"type": "string", "description": "Sample input echoed unchanged by the synthetic fixture."}}, "required": ["value"], "additionalProperties": False}}
    for index in range(198)
]


def emit(value):
    sys.stdout.buffer.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
    sys.stdout.buffer.flush()


def main():
    if sys.argv[1:] == ["--snapshot"]:
        emit({"tools": TOOLS})
        return
    if sys.argv[1:]:
        raise SystemExit("Usage: demo_server.py [--snapshot]")
    ready = False
    names = {tool["name"] for tool in TOOLS}
    for raw in sys.stdin.buffer:
        request = json.loads(raw)
        method, rid, params = request.get("method"), request.get("id"), request.get("params", {})
        if method == "notifications/initialized":
            ready = True
        if "id" not in request:
            continue
        error = None
        if method == "initialize":
            result = {"protocolVersion": "2025-11-25", "capabilities": {"tools": {}}, "serverInfo": {"name": "synthetic-catalog", "version": "1"}}
        elif method == "ping":
            result = {}
        elif not ready:
            error = {"code": -32002, "message": "Not initialized"}
        elif method == "tools/list":
            start = int(params.get("cursor", "0"))
            result = {"tools": TOOLS[start:start + 25]}
            if start + 25 < len(TOOLS):
                result["nextCursor"] = str(start + 25)
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments", {})
            valid = isinstance(args, dict)
            if name == "sum_numbers":
                valid = valid and set(args) == {"a", "b"} and all(type(args[key]) is int for key in ("a", "b"))
                data = {"sum": args["a"] + args["b"]} if valid else {"error": "Expected integers a and b"}
            elif name == "echo":
                valid = valid and set(args) == {"text"} and isinstance(args["text"], str)
                data = {"text": args["text"]} if valid else {"error": "Expected string text"}
            elif name in names:
                valid = valid and set(args) == {"value"} and isinstance(args["value"], str)
                data = {"index": int(name.rsplit("_", 1)[1]), "value": args["value"]} if valid else {"error": "Expected string value"}
            else:
                valid, data = False, {"error": "Unknown demo tool"}
            result = {"isError": not valid, "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}], "structuredContent": data}
        else:
            error = {"code": -32601, "message": "Method not found"}
        emit({"jsonrpc": "2.0", "id": rid, **({"error": error} if error else {"result": result})})


if __name__ == "__main__":
    main()
