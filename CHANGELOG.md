# Changelog

## [0.1.0] - 2026-12-28

First stable SemVer source release promoted from `v0.1.0-preview.2` (Python 3.11+ standard library only, zero runtime dependencies).

### Changed

- Promoted package version from `0.1.0-preview.1` / `v0.1.0-preview.2` to stable `0.1.0`; `python -m mcp_slim --version` now prints `mcp-slim 0.1.0`.
- Updated `README.md` and `README.zh-CN.md` release badges and headers to target stable `v0.1.0` (`/releases/latest`) and aligned both bilingual READMEs to exact line-for-line parity.
- Added a CLI `--version` regression test in `tests/test_cli.py`.

### Verification

- Offline verification passed with the full local standard-library unittest suite (`python -B -m unittest discover -s tests -v`, 31 tests) and Python bytecode compilation checks (`py_compile` on `mcp_slim/*.py`, `server.py`, and `examples/demo_server.py`).
- Earlier live Windows Codex CLI and external SDK-backed server compatibility runs remain documented with their dated scopes and limitations in `docs/compatibility.md`; no live external hosts were re-tested during this offline release promotion.

## 0.1.0-preview.2 — 2026-12-13

Documentation, workflow onboarding, and community template updates (no breaking runtime or protocol changes).

### Added

- Five-minute real-workflow onboarding guides (`docs/five-minute-guide.md`, `docs/five-minute-guide.zh-CN.md`) and edited 15-second business call transcript demo (`docs/assets/business-demo.gif`). [#1](https://github.com/LeeJUNhao791/mcp-slim/pull/1)
- Focused GitHub Issue and Pull Request templates under `.github/`. [#2](https://github.com/LeeJUNhao791/mcp-slim/pull/2)
- Direct preview release links in both READMEs. [#3](https://github.com/LeeJUNhao791/mcp-slim/pull/3)

## 0.1.0-preview.1 — 2026-12-06

Initial source preview; Python 3.11+ standard library only.

### Added

- Saved `tools/list` catalog audit with original-byte measurements and a
  documented compact UTF-8 bytes/4 heuristic.
- Offline direct/gateway comparison including discovery request/result and
  call-envelope overhead, with full measured payloads and synthetic examples.
- Local stdio gateway exposing only `discover_tools` and `call_tool`, namespaced
  tool IDs and fixed exact allow lists that default to empty.
- Persistent backend initialization, paginated discovery, bounded transport
  waits, result pass-through, bilingual documentation and cross-platform CI jobs.

### Fixed

- Initial `tools/list` accepts omitted/empty params and null/empty first-page
  cursors with optional request metadata. Nonempty or invalid cursors remain
  rejected. This corrects a startup failure found with an actual Codex client.

### Verification

- 30 local standard-library tests, including real subprocess protocol checks.
- Existing aar-diff and SkillGate stdio services retained original schemas and
  complete results in direct/wrapped comparisons; see dated compatibility record.
- On 2026-12-06 a Windows Codex CLI run using temporary `--approve-for-me`
  settings completed discovery and the included `2 + 5` call, returned sum 7,
  and exited 0. This is a limited host/demo check, not universal compatibility.

### Preview limits

The directory and configuration are fixed per process; changes require restart.
Backend JSON Schemas pass through without complete schema validation. No HTTP,
OAuth, hot reload or arbitrary code-execution tool is provided. Payload estimates
are not model token counts or invoices, and no billing savings are promised.
