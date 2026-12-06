# Compatibility evidence and protocol scope

Local verification on **2026-12-05**, Windows, used Python **3.11.4** for MCP Slim.
Two existing SDK-backed services ran with Python **3.12.7** and **mcp 2.3.0** in a
separate pre-existing environment. MCP Slim itself imported no third-party SDK.

| Existing backend | Revision | Executed check | Observed result |
| --- | --- | --- | --- |
| [aar-diff](https://github.com/LeeJUNhao791/aar-diff) | `9ec1d67b25a151e5ad8ce5fcf383d54063435389` | `aar_diff_compare` on two equal minimal local JARs | Full direct/wrapped result equality; `isError=false`, structured content retained |
| [SkillGate](https://github.com/LeeJUNhao791/skillgate) | `cd87a0ac9f92b609520c319fc5097fa5ff880578` | `skillgate_audit` on its existing clean-skill example | Full direct/wrapped result equality; `isError=false`, structured content retained |
| SkillGate, same revision | same | Missing local skill directory | Full direct/wrapped error-result equality; `isError=true` retained |
| [MCP-VCR hardened example](https://github.com/LeeJUNhao791/mcp-vcr/blob/main/examples/hardened_mcp.py) | `cd2e4d20de7dc454b08ff9ea3f77705f602c4c88` | `sum_numbers` with `12` and `30` | Full direct/wrapped result equality, text result retained |

Each run initialized a persistent backend, sent `notifications/initialized`,
listed its tools, and called it directly. A separate gateway process then
started all three services, exposed exactly its two fixed tools, discovered the
chosen namespaced tool, and invoked it. The discovered `definition` equaled the
original tool metadata and each wrapped result object equaled the direct result.
Raw commands, exact transcripts and local paths are retained privately by the
maintainer; no private log or absolute machine path is committed here.

These are finite stdio integration checks. They do not establish compatibility
with every MCP server, prove every optional capability, or measure model-driven
tool selection, API cost, remote transport, production workload or task quality.
The lightweight example above is additional coverage, not one of the two
existing SDK-service checks. Tests do not import MCP-VCR transport code.

## Codex CLI startup regression

An actual Codex CLI attempt against revision `22567a9` failed at initial
`tools/list` with JSON-RPC `-32602`: the gateway rejected every nonempty params
object. The previous SDK-client tests sent `{}` and missed this boundary.
The client log records the rejection but does not contain the request body;
it does not prove which optional field Codex sent.

Regression tests reproduced that exact rejection with `cursor: null`, an empty
cursor, and optional request metadata. The gateway now accepts omitted params,
`{}`, and null/empty first-page cursors, including an optional `_meta` object.
Metadata is ignored; nonempty or incorrectly typed cursors and unknown params
remain errors. A real stdio subprocess test includes `cursor: null`.
The complete suite has 30 tests. The startup correction was committed at
`e97d35a`; the observed client result below is separate from those regressions.

### Actual Codex CLI check, 2026-12-06

A fresh **Windows Codex CLI** run against `e97d35a` completed the included local
demo workflow and exited **0**. The actual event stream records:

1. `discover_tools` with `{"query":"sum"}` completed and returned
   `demo/sum_numbers` with its input schema.
2. `call_tool` with `{"tool":"demo/sum_numbers","arguments":{"a":2,"b":5}}`
   completed with `error: null` and CLI event `structured_content: {"sum":7}`.
3. The turn completed; the process exit record was `exit_code: 0`.

The recorded invocation used built-in `--approve-for-me`, temporary
workspace-write automatic review, and per-run MCP command settings. It did not
edit global client configuration. Earlier unsuccessful attempts and the
successful event stream are retained privately; no machine paths, chat IDs or
raw client logs are committed. The first failure remains part of the record.

This proves discovery followed by one deterministic tool invocation under that
specific host, approval configuration and included allow-listed demo. It does
not establish arbitrary-host/approval-mode compatibility, a production workflow,
model quality, or billing savings. The subsequent preview change only updates
the reported version label to `0.1.0-preview.1`; this actual-client check was run
on the functionally identical pre-label revision stated above.

## Reproduce with your local checkouts

Use the revisions above and install `mcp==2.3.0` only in the environment that
runs those **external** servers. Configure their actual Python and `server.py`
paths using this shape (replace placeholders):

```json
{
  "timeout_seconds": 20,
  "servers": [
    {
      "id": "aar",
      "command": ["/path/to/backend-python", "-u", "/path/to/aar-diff/server.py"],
      "allow": ["aar_diff_compare"]
    },
    {
      "id": "skills",
      "command": ["/path/to/backend-python", "-u", "/path/to/skillgate/server.py"],
      "allow": ["skillgate_audit"]
    }
  ]
}
```

Create a new minimal local JAR for the successful comparison; the same archive
can be used as old and new:

```sh
python -c "import zipfile; z=zipfile.ZipFile('sample.jar','x'); z.writestr('META-INF/MANIFEST.MF','Manifest-Version: 1.0\n'); z.close()"
```

Start `python server.py --config your-config.json` through an MCP client. After
initialization, call `discover_tools` with query `aar/aar_diff_compare`, then
`call_tool` with `tool: "aar/aar_diff_compare"` and `arguments` containing the
absolute `old_archive` and `new_archive` paths. Discover `skills/skillgate_audit`
and call it with `skill_dir` pointing at SkillGate's `examples/clean-skill` and
`host: "all"`; repeat with a missing directory for an error result. Compare the
complete JSON objects to direct calls to those servers. Do not infer a passing
audit merely from `isError=false`: inspect the service's structured report.

## Automated local and CI coverage

The standard-library suite launches real test subprocesses. It covers paginated
lists, required initialization ordering, duplicate names, malformed JSON,
repeated cursors, exact policy enforcement, backend requests, error objects,
structured/media results, timeouts, process exit and cleanup when child processes
retain pipes. The included synthetic demo has 200 tools, listed 25 per page.

The workflow defines Windows, Linux and macOS jobs for Python 3.11, 3.12 and
3.13. At the time of the local record, only the Windows execution was observed;
refer to repository Actions for actual hosted runs. A defined job is not a pass.

## Supported subset

Protocol references: [stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports),
[lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle),
[tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
Messages are newline-delimited UTF-8 JSON-RPC. No Content-Length framing is used.

The gateway negotiates a supported protocol version, declares only `tools`,
requires client initialization before normal requests, answers pings, exposes a
single fixed two-tool page, and follows downstream tools/list pagination. It
implements sequential tool requests, not a complete MCP client/server SDK.
Backend sampling/roots/elicitation and other requests are rejected; backend
notifications are ignored. Configuration changes, directory refresh, resource
reads, prompts, cancellation/progress, tasks and HTTP are outside this MVP.
The exact limitations and error/exit behavior are also listed in both READMEs.
