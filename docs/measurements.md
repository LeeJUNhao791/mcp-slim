# Payload measurements, not a billing benchmark

`audit` reads a saved tools/list result, JSON-RPC response, or an array of saved
pages. All pages must belong to one namespace and tool names must be unique.
It does not contact a server or execute tools.

`raw_file_bytes` is the exact original file length, including whitespace and an
optional UTF-8 BOM. Catalog and per-tool measurements use compact JSON with
`ensure_ascii=false`, UTF-8 encoding, `,` and `:` separators, and no final newline.
Every estimated token count is **ceil(payload UTF-8 bytes / 4)**, independently
for that payload. It is a deliberately simple common accounting method, not a
model tokenizer. Unicode, JSON escaping and client serialization affect the
relationship to actual model tokens. No observed API usage or bill is reported.

`compare` models one catalog exposure, one discovery and one subsequent tool
call. The direct path includes the complete tool-definition array and the
direct JSON-RPC call request. The gateway path includes its two definitions,
the discovery JSON-RPC request **and complete response**, and the wrapped call
request. The discovery response contains both textual and structured copies;
both are counted. The same backend result on both paths is excluded.

Initialization, tools/list envelopes, history, hidden client prompts, caching,
repeated discoveries, network latency and model behavior are outside this
scenario. All snapshot tools are assumed allowed. `--call` must appear in the
returned discovery results, so the report cannot silently assume a useful
result when the query/limit does not return it. Empty argument objects are the
default; use `--arguments-json` to measure your scenario's actual example inputs.
The report's `payloads` contains every counted object for inspection.

## Committed reproducible examples

On 2026-12-05 the committed synthetic catalogs were measured with query
`sum numbers`, namespace `demo`, limit `5`, tool `demo/sum_numbers`, and arguments
`{"a":2,"b":5}`. [measurement-results.json](measurement-results.json) records
the inputs' SHA-256, component measurements, method and assumptions.

| Component, compact UTF-8 bytes | 200 synthetic tools | 1 tool |
| --- | ---: | ---: |
| Original saved file (separate from scenario) | 102586 | 458 |
| Direct tool-definition array | 70347 | 244 |
| Two gateway definitions | 728 | 728 |
| Discovery request | 127 | 127 |
| Complete discovery response | 818 | 818 |
| Direct call request | 104 | 104 |
| Wrapped call request | 142 | 142 |
| Direct scenario total | 70451 | 348 |
| Gateway scenario total | 1815 | 1815 |
| Direct minus gateway | 68636 | **-1467** |
| Direct / gateway estimated tokens | 17613 / 455 | 87 / 455 |

The one-tool case grows by 1467 bytes in this scenario. The larger synthetic
case demonstrates payload accounting; it does not predict a client session's
context use, bill, task success or latency. The demo gateway configuration only
allows two tools for a safe quickstart; these offline comparisons explicitly
assume the whole snapshot is allowed, so they do not mix policy filtering with
discovery savings.

From the repository root, using POSIX shell or PowerShell 7:

```sh
python -m mcp_slim compare examples/catalog200.json --query "sum numbers" --call demo/sum_numbers --arguments-json '{"a":2,"b":5}' --out compare-200.json
python -m mcp_slim compare examples/catalog1.json --query "sum numbers" --call demo/sum_numbers --arguments-json '{"a":2,"b":5}' --out compare-1.json
```

Use new output filenames on reruns. No model or backend is called by either
command. For a real backend snapshot, save each tools/list response from your
client, combine pages into a JSON array, then audit that file. Reports can
contain schemas and supplied arguments; review them before sharing.

## Related work

[Anthropic Tool Search](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool)
discovers deferred tools through the Claude API.
[MCPProxy](https://github.com/smart-mcp-proxy/mcpproxy-go) provides broader local
proxy/discovery features. MCP Slim's intentionally narrow contribution is an
inspectable stdlib implementation with saved-catalog accounting and an exact,
fixed, default-deny local policy. This document does not compare those products'
performance or billing.
