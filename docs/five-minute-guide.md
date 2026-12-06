# Five minutes to your first MCP Slim report

[简体中文](five-minute-guide.zh-CN.md) · [15-second business replay](assets/business-demo.gif) · [Feedback template](feedback-template.md)

With Git and Python 3.11+ ready, create an offline report before connecting a client. Five minutes is an onboarding target after prerequisites are available, not an installation or business-task timing promise. The CLI needs no dependencies, model account or API key. Connecting a model client uses your existing client setup.

## 1. Get a fixed source baseline

Use a new, short parent directory. These PowerShell commands also work in POSIX shells through the first report. The executable baseline below is the one used in the 2026-12-06 business acceptance; this guide and replay were added later. Older preview archives do not contain them.

```sh
git clone https://github.com/LeeJUNhao791/mcp-slim.git
cd mcp-slim
git checkout ec7be8985349a23360a9b1eb7972231f1119a5dd
python -m mcp_slim --version
python -m mcp_slim audit examples/catalog200.json --out audit.json
python -m mcp_slim compare examples/catalog200.json --query "sum numbers" --call demo/sum_numbers --out comparison.json
```

Observed on Windows with Python 3.11.4: all three Python commands exit 0; version is `0.1.0-preview.1`. `audit.json` reports 200 tools, 102,586 original-file bytes and 70,347 compact catalog bytes. This catalog is **synthetic**. `comparison.json` includes discovery/call envelopes and assumptions. The comparison executes no backend tool. Its byte/token estimates do not measure billing.

Every `--out` requires a new file. On retry, choose new names; existing outputs are preserved and return exit 2. For your own saved `tools/list` JSON, replace `examples/catalog200.json` with its local path. A smaller catalog may not benefit from a gateway.

## 2. Connect the included demo

Use the [client configuration](../examples/client-config.json), replacing the Python and checkout paths with absolute local paths. The [README connection steps](../README.md#connect-an-mcp-client) show the same setup. The gateway launches trusted local code with your user permissions.

Ask your client to call `discover_tools` with `{"query":"sum"}`, then `call_tool` with:

```json
{"tool":"demo/sum_numbers","arguments":{"a":2,"b":5}}
```

Expect `structuredContent: {"sum":7}`. This executes the deterministic included demo. Discovery alone is not a call or a safety review.

## 3. Reproduce the real business replay (optional)

This is separate from the five-minute first report. Downloads, backend setup and an authenticated model client may take longer. In the same parent directory as `mcp-slim`, clone the two backends and pin their tested source revisions:

```powershell
Set-Location ..
git clone https://github.com/LeeJUNhao791/aar-diff.git
git -C aar-diff checkout 9ec1d67b25a151e5ad8ce5fcf383d54063435389
git clone https://github.com/LeeJUNhao791/skillgate.git
git -C skillgate checkout cd87a0ac9f92b609520c319fc5097fa5ff880578
python -m venv mcp-backend-env
$backendPython = (Resolve-Path 'mcp-backend-env/Scripts/python.exe').Path
& $backendPython -m pip install 'mcp==2.3.0'
& $backendPython -m pip check
```

MCP Slim itself remains standard-library only. Create `gateway-business.json` outside the source checkouts using your actual absolute paths. This allows exactly the two named backend tools:

```json
{
  "timeout_seconds": 20,
  "servers": [
    {"id":"aar","command":["C:/src/mcp-backend-env/Scripts/python.exe","-B","C:/src/aar-diff/server.py"],"allow":["aar_diff_compare"]},
    {"id":"skills","command":["C:/src/mcp-backend-env/Scripts/python.exe","-B","C:/src/skillgate/server.py"],"allow":["skillgate_audit"]}
  ]
}
```

Configure a local stdio client to launch your Python with absolute arguments `mcp-slim/server.py --config gateway-business.json`. Use the [README client JSON shape](../README.md#connect-an-mcp-client), with each argument as a separate array item. Keep your usual client approval settings; no global setting change is required.

For the archive task, obtain the unmodified public [WebRTC 104.5112.10 AAR](https://repo.maven.apache.org/maven2/io/github/webrtc-sdk/android/104.5112.10/android-104.5112.10.aar) and [150.7871.01 AAR](https://repo.maven.apache.org/maven2/io/github/webrtc-sdk/android/150.7871.01/android-150.7871.01.aar). Save them outside the repositories and compare their SHA-256 values with the [replay provenance](assets/business-demo.provenance.json). You can substitute archives you are authorized to inspect; the example counts then change.

Ask the client to discover `aar/aar_diff_compare` and call it with absolute `old_archive` and `new_archive` paths. Then discover `skills/skillgate_audit` and call it on your absolute `skillgate/skills/skillgate` directory with `host: "codex"`. These are the `call_tool` argument shapes; replace the example paths:

```json
{"tool":"aar/aar_diff_compare","arguments":{"old_archive":"C:/inputs/android-104.5112.10.aar","new_archive":"C:/inputs/android-150.7871.01.aar"}}
{"tool":"skills/skillgate_audit","arguments":{"skill_dir":"C:/src/skillgate/skills/skillgate","host":"codex"}}
```

Optional recovery check: audit a deliberately missing skill directory first. Expect `[E_INPUT_INVALID]`, then retry the real directory in the same session. Never treat an input error as a passing audit.

## What the actual run established

On 2026-12-06, Windows Codex CLI `0.174.0-alpha.17` completed both tasks through Slim, using per-run configuration and built-in automatic review. Complete direct/wrapped results, and the actual Codex event content/structured values, matched. Both Codex processes exited 0.

| Business report | Observed result |
| --- | --- |
| WebRTC 104 → 150 | `breaking`, exit 1; 87 breaking, 0 warnings, 307 additive; JVM/JNI breaking, 16 KB/manifest compatible |
| Packaged SkillGate skill, host Codex | `pass`, exit 0; 0 errors, 0 warnings, **58 not_checked**; Pack/Poison/Host pass; Trial/Provenance **not_run** |
| Intentional missing directory | Tool-level input error, followed by successful recovery |

The archive result rejects a drop-in upgrade; it is a successful analysis with a negative business finding. The full archive tool result was 466,841 compact UTF-8 JSON bytes. Slim preserved it; the gateway does not compress business results. Byte sizes are not token or invoice measurements. Whole Codex tasks took 52.34 s and 56.75 s, including host/model/review work; these are not gateway benchmarks.

The [15-second animation](assets/business-demo.gif) is an **edited transcript rendering, not a live screen recording or a 15-second execution claim**. [Sanitized events](assets/business-transcript.json) and [input/source/media hashes](assets/business-demo.provenance.json) identify its evidence. Static archive/skill checks do not establish device or runtime behavior, host loading, security certification or production readiness.

## If you get stuck

No discovery result: check exact original names in `allow`, then restart after config changes. Startup failure: select the backend environment's Python and verify MCP 2.3.0 there. A tool error: inspect `isError` and the structured business status, not only the client process exit. [Share a short, sanitized first-use report](feedback-template.md).
