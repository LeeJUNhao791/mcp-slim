import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mcp_slim.client import StdioClient


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.snapshot = self.directory / "list.json"
        self.snapshot.write_text(json.dumps({"tools": [{"name": "echo", "description": "Return echo text", "inputSchema": {"type": "object"}}]}), encoding="utf-8")

    def run_cli(self, *args, data=None):
        return subprocess.run([sys.executable, "-m", "mcp_slim", *map(str, args)], cwd=ROOT, input=data, capture_output=True, timeout=10)

    def config(self, command=None):
        path = self.directory / "config.json"
        path.write_text(json.dumps({"servers": [{"id": "demo", "command": command or [sys.executable, "-u", str(ROOT / "tests/fixture_server.py")], "allow": ["echo"]}]}), encoding="utf-8")
        return path

    def test_version_output(self):
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8").strip(), "mcp-slim 0.1.0")

    def test_audit_stdout_and_exclusive_output(self):
        result = self.run_cli("audit", self.snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["tool_count"], 1)
        output = self.directory / "audit.json"
        self.assertEqual(self.run_cli("audit", self.snapshot, "--out", output).returncode, 0)
        original = output.read_bytes()
        self.assertEqual(self.run_cli("audit", self.snapshot, "--out", output).returncode, 2)
        self.assertEqual(output.read_bytes(), original)

    def test_comparison_contains_discovery_data_and_negative_result(self):
        result = self.run_cli("compare", self.snapshot, "--query", "echo", "--call", "demo/echo")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertLess(report["scenario"]["difference_utf8_bytes"], 0)
        self.assertEqual(report["payloads"]["discover_result"]["result"]["structuredContent"]["tools"][0]["id"], "demo/echo")

    def test_input_errors_have_exit_two_no_stdout(self):
        for args in (("audit", self.directory / "missing.json"), ("compare", self.snapshot, "--query", "unknown", "--call", "demo/echo"), ("compare", self.snapshot, "--query", "echo", "--call", "demo/echo", "--arguments-json", "[]")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"mcp-slim", result.stderr)

    def test_wrap_real_wire_and_frontend_eof_cleans_child(self):
        with StdioClient([sys.executable, "-m", "mcp_slim", "wrap", "--config", str(self.config())], timeout=3, cwd=ROOT) as client:
            client.initialize()
            self.assertEqual(len(client.list_tools()), 2)
            self.assertEqual(len(client.request("tools/list", {"cursor": None})["tools"]), 2)
            result = client.request("tools/call", {"name": "call_tool", "arguments": {"tool": "demo/echo", "arguments": {"n": 5}}})
            self.assertEqual(result["structuredContent"]["arguments"], {"n": 5})
        self.assertEqual(client.process.returncode, 0)

    def test_backend_startup_failure_has_exit_three(self):
        result = self.run_cli("wrap", "--config", self.config(["mcp-slim-missing-executable"]))
        self.assertEqual(result.returncode, 3)
        self.assertEqual(result.stdout, b"")

    def test_server_entrypoint_from_an_unrelated_directory(self):
        with StdioClient([sys.executable, str(ROOT / "server.py"), "--config", str(self.config())], timeout=3, cwd=self.directory) as client:
            client.initialize()
            self.assertEqual(len(client.list_tools()), 2)

    def test_bad_json_line_does_not_pollute_or_end_protocol(self):
        result = self.run_cli("wrap", "--config", self.config(), data=b"bad json\n{\"jsonrpc\":\"2.0\",\"id\":8,\"method\":\"ping\"}\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(responses[0]["error"]["code"], -32700)
        self.assertEqual(responses[1]["result"], {})

    def test_demo_snapshot_and_paged_live_service(self):
        result = subprocess.run([sys.executable, "examples/demo_server.py", "--snapshot"], cwd=ROOT, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)["tools"]), 200)
        with StdioClient([sys.executable, "-u", "examples/demo_server.py"], timeout=2, cwd=ROOT) as client:
            client.initialize()
            self.assertEqual(len(client.list_tools()), 200)
            added = client.request("tools/call", {"name": "sum_numbers", "arguments": {"a": 2, "b": 5}})
            self.assertEqual(added["structuredContent"], {"sum": 7})
            invalid = client.request("tools/call", {"name": "sum_numbers", "arguments": {"a": True, "b": 5}})
            self.assertTrue(invalid["isError"])
