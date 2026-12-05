# Security

MCP Slim runs locally over stdio. Backend command configurations are trusted
executable code and may access the same files, network and environment as you.
Review commands before running them. `shell=False` is not a sandbox. Request
arguments never select a command or become command-line code.

Every backend has an exact `allow` array; omitted means empty. Discovery and
invocation enforce it. No wildcard, runtime policy modification, HTTP listener,
OAuth flow, arbitrary eval/exec tool, or automatic call retry is provided.
Allow-listed tools can still have side effects. Tool descriptions and results
may contain untrusted instructions; clients must apply their own approvals.

Only the gateway's own argument shapes and metadata envelopes are checked.
Original backend JSON Schemas are returned unchanged, not fully validated.
The backend must validate inputs and outputs. Resource and sampling requests
are not forwarded. On transport errors/timeouts a direct backend process is
closed. Descendant-process cleanup is not guaranteed; choose trusted servers
that close their own children. Inherited environment and stderr may contain
secrets; do not publish raw logs. Output reports may contain full tool schemas
and supplied example arguments.

For vulnerabilities, use GitHub's private vulnerability reporting if enabled,
or a maintainer's public contact option. Do not include credentials or exploit
details in a public issue before maintainers can assess them.
