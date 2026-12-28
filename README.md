# MCP Slim

[![CI](https://github.com/LeeJUNhao791/mcp-slim/actions/workflows/ci.yml/badge.svg)](https://github.com/LeeJUNhao791/mcp-slim/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/mcp-slim)](https://github.com/LeeJUNhao791/mcp-slim/releases/latest)
[![MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[中文](README.zh-CN.md) · [Measurement method](docs/measurements.md) · [Compatibility](docs/compatibility.md)

Stable release [**v0.1.0**](https://github.com/LeeJUNhao791/mcp-slim/releases/tag/v0.1.0) — source release, zero dependencies; `python -m mcp_slim --version` prints `mcp-slim 0.1.0`. See [CHANGELOG.md](CHANGELOG.md).

Audit a saved MCP `tools/list` catalog, then optionally route trusted local stdio servers through exactly two tools: **`discover_tools`** and **`call_tool`**. Python 3.11+, standard library only. No install, API key or model account needed.

This is a small inspectable gateway with offline payload accounting and an explicit allow list. Dynamic tool discovery already exists in [Anthropic Tool Search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool) and [MCPProxy](https://github.com/smart-mcp-proxy/mcpproxy-go). MCP Slim makes no novelty, universal compatibility, 95% billing savings, or zero-restart claim. Clients that already defer tools may need no gateway.

## Start with a real workflow

[Five-minute source guide](docs/five-minute-guide.md) · [First-use feedback](docs/feedback-template.md)

![Edited transcript rendering of actual Codex business calls; not a live screen recording](docs/assets/business-demo.gif)

Real WebRTC archive comparison and a packaged Skill audit through Slim. This is a 15-second edited transcript rendering; the actual tasks took 52.34 s and 56.75 s. [Inputs, source revisions and evidence limits](docs/five-minute-guide.md#what-the-actual-run-established).

## Try it from source

[Download source ZIP](https://github.com/LeeJUNhao791/mcp-slim/archive/refs/heads/main.zip), extract it, and open a terminal in the extracted folder. Or:

```sh
git clone https://github.com/LeeJUNhao791/mcp-slim.git
cd mcp-slim
python -m mcp_slim --version
python -m mcp_slim audit examples/catalog200.json --out audit.json
python -m mcp_slim compare examples/catalog200.json --query "sum numbers" --call demo/sum_numbers --out comparison.json
```

`audit.json` separates original file bytes from compact JSON estimates. `comparison.json` includes all measured payloads and discovery overhead. The comparison is offline: `--call` selects an example envelope and executes nothing. Optional `--arguments-json '{"a":2,"b":5}'` measures those arguments too (POSIX shells or PowerShell 7). The committed example numbers use these arguments. Every `--out` creates a **new file**; existing files cause exit 2 and stay intact. Omit `--out` to write JSON to stdout. The 200-tool catalog is explicitly synthetic.

## Connect an MCP client

On **2026-12-06**, an actual Windows Codex CLI run completed `discover_tools` followed by `call_tool` with the included demo, returned sum **7** for `2 + 5`, and exited 0. That run used `--approve-for-me` with temporary workspace-write automatic review and per-run MCP settings; it did not change global settings. This verifies that specific client/demo configuration, not arbitrary hosts or approval modes. The earlier startup failure and fix for optional first-page cursors are recorded in [compatibility evidence](docs/compatibility.md#codex-cli-startup-regression).

Copy [examples/client-config.json](examples/client-config.json) into your client's MCP configuration, replacing both paths with actual absolute paths. Forward slashes work in Windows JSON paths. Set `command` to your Python 3.11+ executable if `python` is not on the client's PATH.

```json
{
  "mcpServers": {
    "mcp-slim": {
      "command": "python",
      "args": ["/path/to/mcp-slim/server.py", "--config", "/path/to/mcp-slim/examples/gateway.json"]
    }
  }
}
```

`server.py` works from any client working directory. It waits for MCP JSON-RPC on stdin and writes only protocol messages on stdout. The module equivalent is `python -m mcp_slim wrap --config examples/gateway.json` from this checkout.

Ask the client to discover a tool, then call its returned ID:

```json
{"name":"discover_tools","arguments":{"query":"sum","limit":5}}
{"name":"call_tool","arguments":{"tool":"demo/sum_numbers","arguments":{"a":2,"b":5}}}
```

These are `tools/call` parameter objects, not complete JSON-RPC requests. The demo returns `structuredContent: {"sum":7}`. Discovery uses case-insensitive name/description substring matching: all query words must match. Empty query lists allowed tools, in stable ID order. `limit` is 1–20, default 5; refine the query when `matched_count` exceeds `returned_count`.

## Configure trusted backends

[examples/gateway.json](examples/gateway.json) runs the included paged demo:

```json
{
  "timeout_seconds": 10,
  "servers": [
    {
      "id": "demo",
      "command": ["python", "-u", "demo_server.py"],
      "allow": ["sum_numbers", "echo"]
    }
  ]
}
```

`command` is a fixed argv array, launched with `shell=False`. Optional `cwd` defaults to the configuration folder; relative `cwd` resolves there too. The environment is inherited and backend stderr is inherited. This runs trusted code with your user permissions; it is not a sandbox.

Server IDs contain 1–64 ASCII letters, digits, `_` or `-`. IDs must be unique; tool IDs are `server/original_name`, so different backends may reuse a tool name. `allow` contains **exact original names**, with no wildcard. Omitted or empty means no discovered or callable tools. Unknown allowed names fail startup rather than silently expanding access. Only allowed tools are returned by discovery. Configuration and catalogs are fixed for a process; restart after changes.

The gateway starts one persistent process per backend, negotiates initialization, sends `notifications/initialized`, and follows `tools/list` pagination. A failed backend startup fails the whole gateway. It never silently drops a server.

## Scope and limits

- Supports the common stdio tools subset of MCP `2024-11-05`, `2025-03-26`, `2025-06-18` and `2025-11-25`, with negotiation. Upstream listing has one page containing the two fixed tools; an absent, null or empty cursor selects it. Nonempty cursors are rejected. Downstream listing follows up to 1,000 pages.
- Preserves the backend tool result object, including `isError`, text/media, `structuredContent` and `_meta`. Backend JSON-RPC errors retain their original error object in `error.data.backend_error`.
- Checks configuration, metadata shape, and the gateway's own argument types. **It is not a complete JSON Schema validator.** Backend `inputSchema` and `outputSchema` pass through unchanged; the backend validates its own arguments and outputs. Discovery does not make a tool safe to run.
- Sequential requests, 8 MiB per JSON line, finite read/write timeouts. A timeout or protocol failure closes that direct backend; calls are never automatically retried or restarted. A timed-out call may already have had side effects. Other backends stay available.
- No HTTP/OAuth, watch/hot reload, resources, prompts, tasks, sampling, elicitation, roots, progress forwarding, or cancellation forwarding. Backend pings are answered, unsupported backend requests rejected, notifications ignored. Frontend request `_meta` is not forwarded to the backend. Closing direct processes is bounded; descendant cleanup is the backend's responsibility.

Exit codes: **0** report written or normal stdio EOF; **2** invalid input/config or output-file error; **3** backend startup/protocol failure or oversized frontend line; **130** interruption. A handled tool error does not make the server exit: inspect the JSON-RPC error or `isError` field. A transport error during a call is returned as an error result, and that backend remains closed for the session.

## Verify

```sh
python -m unittest discover -s tests -v
python -m compileall -q mcp_slim server.py examples/demo_server.py
```

Tests use real subprocesses with initialization ordering, pagination, collision and policy checks, structured/error pass-through, malformed messages, process exit, blocked writes and inherited pipe cleanup. CI defines Windows/Linux/macOS jobs for Python 3.11–3.13. [Compatibility evidence](docs/compatibility.md) records the actually tested local OS, versions and two existing SDK-backed services; configured CI jobs are not themselves evidence that every platform has passed.

MIT licensed. See [contributing](CONTRIBUTING.md), [security](SECURITY.md) and [community conduct](CODE_OF_CONDUCT.md).
