"""Saved catalog validation and explicitly heuristic payload accounting."""

import json
import math
from pathlib import Path


def compact_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def load_json(raw):
    def reject_constant(value):
        raise ValueError(f"Non-JSON number: {value}")
    return json.loads(raw, parse_constant=reject_constant)


def validate_tools(tools):
    if not isinstance(tools, list):
        raise ValueError("tools must be an array")
    names = set()
    for tool in tools:
        if (not isinstance(tool, dict) or not isinstance(tool.get("name"), str)
                or not tool["name"] or not isinstance(tool.get("inputSchema"), dict)
                or ("description" in tool and not isinstance(tool["description"], str))):
            raise ValueError("Each tool needs a nonempty name, object inputSchema and optional string description")
        if tool["name"] in names:
            raise ValueError(f"Duplicate tool name: {tool['name']}")
        names.add(tool["name"])
    return tools


def snapshot_tools(raw):
    saved = load_json(raw.decode("utf-8-sig"))
    pages = saved if isinstance(saved, list) else [saved]
    tools = []
    for page in pages:
        if not isinstance(page, dict):
            raise ValueError("Expected a tools/list result, JSON-RPC response, or array of pages")
        result = page.get("result", page)
        if not isinstance(result, dict) or "tools" not in result:
            raise ValueError("Snapshot has no tools/list tools array")
        tools.extend(validate_tools(result["tools"]))
    return validate_tools(tools)


def measure(value):
    size = len(compact_bytes(value))
    return {"utf8_bytes": size, "estimated_tokens": math.ceil(size / 4)}


def audit_snapshot(raw):
    tools = snapshot_tools(raw)
    return {
        "report_version": 1,
        "method": {
            "serialization": "UTF-8 JSON, ensure_ascii=false, compact separators; no trailing newline",
            "estimate": "ceil(utf8_bytes / 4), independently for each measured payload",
            "limitation": "Heuristic only: not a model tokenizer, observed context, billable tokens, or invoice.",
        },
        "raw_file_bytes": len(raw),
        "tool_count": len(tools),
        "catalog": measure(tools),
        "tools": [{"name": tool["name"], **measure(tool)} for tool in tools],
    }


def compare_catalog(tools, selected, query, limit, tool_id, arguments, matched_count=None):
    from .gateway import PUBLIC_TOOLS, discovery_result

    parts = {
        "direct_catalog": tools,
        "gateway_catalog": PUBLIC_TOOLS,
        "discover_request": {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "discover_tools", "arguments": {"query": query, "limit": limit}}},
        "discover_result": {"jsonrpc": "2.0", "id": 1, "result": discovery_result(selected, len(selected) if matched_count is None else matched_count)},
        "direct_call_request": {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool_id.split("/", 1)[-1], "arguments": arguments}},
        "wrapped_call_request": {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "call_tool", "arguments": {"tool": tool_id, "arguments": arguments}}},
    }
    measured = {key: measure(value) for key, value in parts.items()}
    direct_keys = ("direct_catalog", "direct_call_request")
    gateway_keys = ("gateway_catalog", "discover_request", "discover_result", "wrapped_call_request")
    direct = sum(measured[key]["utf8_bytes"] for key in direct_keys)
    gateway = sum(measured[key]["utf8_bytes"] for key in gateway_keys)
    return {
        "components": measured,
        "scenario": {
            "direct_utf8_bytes": direct, "gateway_utf8_bytes": gateway,
            "difference_utf8_bytes": direct - gateway,
            "direct_estimated_tokens": sum(measured[key]["estimated_tokens"] for key in direct_keys),
            "gateway_estimated_tokens": sum(measured[key]["estimated_tokens"] for key in gateway_keys),
            "assumptions": "One catalog exposure, one discovery and one call; all snapshot tools assumed allowed. Same tool result on both paths is excluded. Initialization, tools/list envelopes, history, hidden client prompts and repeated discoveries are excluded. No timing or billing claim.",
        },
        "payloads": parts,
    }


def write_new(path, value):
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(payload)
