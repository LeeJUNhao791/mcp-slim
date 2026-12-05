import json
import math
from pathlib import Path
import tempfile
import unittest

from mcp_slim.audit import audit_snapshot, compact_bytes, compare_catalog, write_new


TOOL = {"name": "lookup", "description": "Find café notes", "inputSchema": {"type": "object"}}


class AuditTests(unittest.TestCase):
    def test_reports_original_and_compact_bytes_separately(self):
        raw = json.dumps({"jsonrpc": "2.0", "id": 4, "result": {"tools": [TOOL]}}, indent=2).encode()
        report = audit_snapshot(raw)
        self.assertEqual(report["raw_file_bytes"], len(raw))
        self.assertEqual(report["catalog"]["utf8_bytes"], len(compact_bytes([TOOL])))
        self.assertEqual(report["catalog"]["estimated_tokens"], math.ceil(len(compact_bytes([TOOL])) / 4))
        self.assertEqual(report["tool_count"], 1)
        self.assertIn("not", report["method"]["limitation"])

    def test_supports_saved_result_and_multiple_pages(self):
        self.assertEqual(audit_snapshot(compact_bytes({"tools": [TOOL]}))["tool_count"], 1)
        pages = [{"result": {"tools": [TOOL], "nextCursor": "x"}}, {"tools": [{**TOOL, "name": "other"}]}]
        self.assertEqual(audit_snapshot(compact_bytes(pages))["tool_count"], 2)

    def test_rejects_invalid_or_duplicate_tool_metadata(self):
        for value in ({}, {"tools": ["bad"]}, {"tools": [TOOL, TOOL]}, {"tools": [{"name": "x"}]}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit_snapshot(compact_bytes(value))

    def test_comparison_accounts_for_discovery_and_can_be_negative(self):
        report = compare_catalog([TOOL], [TOOL], "lookup", 5, "demo/lookup", {})
        parts = report["components"]
        total = sum(parts[key]["utf8_bytes"] for key in ("gateway_catalog", "discover_request", "discover_result", "wrapped_call_request"))
        direct = parts["direct_catalog"]["utf8_bytes"] + parts["direct_call_request"]["utf8_bytes"]
        self.assertEqual(report["scenario"]["gateway_utf8_bytes"], total)
        self.assertEqual(report["scenario"]["direct_utf8_bytes"], direct)
        self.assertEqual(report["scenario"]["difference_utf8_bytes"], direct - total)
        self.assertLess(report["scenario"]["difference_utf8_bytes"], 0)

    def test_new_output_never_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            write_new(path, {"first": 1})
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                write_new(path, {"second": 2})
            self.assertEqual(path.read_bytes(), original)
