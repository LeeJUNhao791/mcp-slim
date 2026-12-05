"""Fixed public tool definitions and local allow-listed routing."""

import math
from pathlib import Path
import re

from . import __version__
from .audit import compact_bytes, load_json
from .client import ClientError, RemoteError, StdioClient, VERSIONS


PUBLIC_TOOLS = [
    {
        "name": "discover_tools",
        "description": "Find allowed backend tools by name/description. All query words must match. Returns original schemas and namespaced IDs; use call_tool to invoke one.",
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5}}, "required": ["query"], "additionalProperties": False},
    },
    {
        "name": "call_tool",
        "description": "Call an explicitly allowed backend tool by the server/tool ID returned by discover_tools. Backend validates its arguments. Calls are never retried.",
        "inputSchema": {"type": "object", "properties": {"tool": {"type": "string"}, "arguments": {"type": "object"}}, "required": ["tool", "arguments"], "additionalProperties": False},
    },
]


def discovery_result(tools, total):
    data = {"tools": tools, "matched_count": total, "returned_count": len(tools)}
    return {"content": [{"type": "text", "text": compact_bytes(data).decode("utf-8")}], "structuredContent": data, "isError": False}


def load_config(path):
    path = Path(path).resolve()
    config = load_json(path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict) or set(config) - {"servers", "timeout_seconds"}:
        raise ValueError("Config fields: servers, timeout_seconds")
    timeout = config.get("timeout_seconds", 10)
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout_seconds must be a finite positive number")
    servers = config.get("servers")
    if not isinstance(servers, list):
        raise ValueError("servers must be an array")
    normalized, ids = [], set()
    for server in servers:
        if not isinstance(server, dict) or set(server) - {"id", "command", "allow", "cwd"}:
            raise ValueError("Server fields: id, command, allow, cwd")
        sid, command, allow = server.get("id"), server.get("command"), server.get("allow", [])
        if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", sid) or sid in ids:
            raise ValueError("Server IDs must be unique 1-64 character ASCII letters, numbers, _ or -")
        if not isinstance(command, list) or not command or any(not isinstance(arg, str) or not arg or "\x00" in arg for arg in command):
            raise ValueError("command must be a nonempty argv array; shell strings are not accepted")
        if not isinstance(allow, list) or any(not isinstance(name, str) or not name for name in allow) or len(set(allow)) != len(allow):
            raise ValueError("allow must be an array of unique exact tool names; defaults to []")
        configured_cwd = server.get("cwd", ".")
        if not isinstance(configured_cwd, str) or not configured_cwd:
            raise ValueError("cwd must be a nonempty directory string")
        cwd = (path.parent / configured_cwd).resolve()
        if not cwd.is_dir():
            raise ValueError("Configured cwd does not exist")
        normalized.append({"id": sid, "command": command, "allow": allow, "cwd": str(cwd)})
        ids.add(sid)
    return {"servers": normalized, "timeout_seconds": timeout}


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        self.error = {"code": code, "message": message}
        if data is not None:
            self.error["data"] = data


class Gateway:
    def __init__(self, config):
        self.config = config
        self.clients, self.catalog = {}, {}
        self.state = "new"

    def __enter__(self):
        try:
            for server in self.config["servers"]:
                client = StdioClient(server["command"], timeout=self.config["timeout_seconds"], cwd=server["cwd"])
                self.clients[server["id"]] = client
                client.__enter__()
                client.initialize()
                tools = client.list_tools()
                names = {tool["name"] for tool in tools}
                if set(server["allow"]) - names:
                    raise ValueError(f"Unknown allowed tool in server {server['id']}")
                for tool in tools:
                    if tool["name"] in server["allow"]:
                        self.catalog[f"{server['id']}/{tool['name']}"] = tool
            return self
        except BaseException:
            self.close()
            raise

    def discover(self, query, limit=5):
        terms = query.casefold().split()
        matches = [{"id": tid, "definition": definition} for tid, definition in sorted(self.catalog.items())
                   if all(term in (tid + " " + definition.get("description", "")).casefold() for term in terms)]
        return discovery_result(matches[:limit], len(matches))

    def handle(self, message):
        request_id = message.get("id") if isinstance(message, dict) else None
        try:
            if (not isinstance(message, dict) or message.get("jsonrpc") != "2.0"
                    or not isinstance(message.get("method"), str)
                    or ("id" in message and type(request_id) not in (int, str))):
                request_id = None
                raise RpcError(-32600, "Invalid JSON-RPC request")
            method = message["method"]
            params = message.get("params", {})
            if "id" not in message:
                if method == "notifications/initialized" and self.state == "initialized":
                    self.state = "ready"
                return None
            if not isinstance(params, dict):
                raise RpcError(-32602, "params must be an object")
            result = self._dispatch(method, params)
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except RpcError as exc:
            return {"jsonrpc": "2.0", "id": request_id, "error": exc.error}

    def _dispatch(self, method, params):
        if method == "ping":
            return {}
        if method == "initialize":
            if self.state != "new":
                raise RpcError(-32600, "Already initialized")
            if (not isinstance(params.get("protocolVersion"), str)
                    or not isinstance(params.get("capabilities"), dict)
                    or not isinstance(params.get("clientInfo"), dict)):
                raise RpcError(-32602, "initialize needs protocolVersion, capabilities and clientInfo")
            version = params["protocolVersion"] if params["protocolVersion"] in VERSIONS else VERSIONS[0]
            self.state = "initialized"
            return {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": {"name": "mcp-slim", "version": __version__}}
        if self.state != "ready":
            raise RpcError(-32002, "Send initialize then notifications/initialized first")
        if method == "tools/list":
            if (set(params) - {"cursor", "_meta"} or params.get("cursor") not in (None, "")
                    or not isinstance(params.get("_meta", {}), dict)):
                raise RpcError(-32602, "Unknown cursor or invalid tools/list parameters")
            return {"tools": PUBLIC_TOOLS}
        if method != "tools/call":
            raise RpcError(-32601, "Method not found")
        if set(params) - {"name", "arguments", "_meta"}:
            raise RpcError(-32602, "Unknown tools/call parameter")
        name, arguments = params.get("name"), params.get("arguments", {})
        if not isinstance(arguments, dict):
            raise RpcError(-32602, "arguments must be an object")
        if name == "discover_tools":
            query, limit = arguments.get("query"), arguments.get("limit", 5)
            if (set(arguments) - {"query", "limit"} or not isinstance(query, str)
                    or type(limit) is not int or not 1 <= limit <= 20):
                raise RpcError(-32602, "discover_tools needs string query and integer limit 1..20")
            return self.discover(query, limit)
        if name != "call_tool":
            raise RpcError(-32602, "Unknown public tool")
        tid, backend_arguments = arguments.get("tool"), arguments.get("arguments")
        if set(arguments) != {"tool", "arguments"} or not isinstance(tid, str) or not isinstance(backend_arguments, dict):
            raise RpcError(-32602, "call_tool needs string tool and object arguments")
        if tid not in self.catalog:
            return {"isError": True, "content": [{"type": "text", "text": "Tool is not explicitly allowed or does not exist"}]}
        sid, tool = tid.split("/", 1)
        try:
            return self.clients[sid].request("tools/call", {"name": tool, "arguments": backend_arguments})
        except RemoteError as exc:
            raise RpcError(-32010, "Backend JSON-RPC error", {"backend_error": exc.error}) from exc
        except ClientError as exc:
            return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}

    def close(self):
        for client in self.clients.values():
            client.close()

    def __exit__(self, *_args):
        self.close()
