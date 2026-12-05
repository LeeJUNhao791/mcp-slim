# MCP Slim MVP design

The approved scope is a Python 3.11+ standard-library tool-catalog audit and
local stdio gateway. The implementation uses newline-delimited UTF-8 JSON-RPC,
not Content-Length framing and not one subprocess per request.

## Decisions

- `audit` reads saved `tools/list` JSON; it never launches those tools. Report
  original file bytes and deterministic compact JSON measurements using the
  same `ceil(UTF-8 bytes / 4)` heuristic everywhere. This is not a tokenizer,
  model context observation, invoice, or billable-token benchmark.
- `wrap` loads trusted argv commands from a local JSON configuration and starts
  persistent backends without a shell. A configured working directory resolves
  relative to the configuration. Environment is inherited. Backends are trusted
  executable code; this gateway is not a sandbox.
- Initialize each backend, send `notifications/initialized`, then consume all
  `tools/list` pages. Freeze the directory for this process. No watch, refresh,
  OAuth, HTTP, arbitrary code execution tool, or restart claim.
- Publish exactly `discover_tools` and `call_tool`. Discovery returns full
  original schemas of matching allowed tools. Case-insensitive substring terms
  must all match name/description; stable lexical order avoids opaque ranking.
- Tool IDs are `server/tool`; server IDs cannot contain `/`. An exact per-server
  allow list defaults to empty. Discovery and calls both enforce it; no glob.
- Forward successful tool result objects verbatim, including `isError`, images,
  structured content and metadata. Surface backend JSON-RPC errors with their
  original error in error data. Timeouts close the backend and never retry a
  potentially side-effecting call. Other backends remain usable.
- Validate configuration, gateway arguments, and tool metadata shape. Backend
  JSON Schemas are passed through; backend arguments and output schemas are
  not fully validated by this gateway. The backend owns that validation.

## Files and verification

`mcp_slim/audit.py` owns snapshots and accounting; `client.py` owns subprocess
transport/lifecycle; `gateway.py` owns policy and JSON-RPC dispatch; `cli.py`
owns commands and exit status. `examples/demo_server.py` is a deterministic
paged many-tool service, not a claimed production integration.

Tests first: audit measurements and output preservation; real subprocess
handshake/pagination/policy/pass-through; invalid JSON, RPC errors, timeouts,
process exit, initialization ordering and cleanup. Run the same suite on
Windows, Linux and macOS in CI. A separate reproducible local integration
checks at least two existing stdio services. The report compares a direct
catalog with two gateway definitions, then includes discovery request/result
and call-envelope overhead. It reports small-catalog losses as well as gains.

## Positioning

Dynamic tool discovery already exists in Anthropic Tool Search and MCPProxy.
MCP Slim is a small inspectable alternative for saved-catalog accounting and a
fixed default-deny local routing configuration. It makes no novelty, 95% cost
savings, model quality, universal compatibility, or zero-restart claim.
