import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

from mcp_slim.client import ClientError, StdioClient
from mcp_slim.gateway import Gateway, load_config


FIXTURE = str(Path(__file__).with_name("fixture_server.py"))


def server(name="one", mode="normal", allow=None):
    result = {"id": name, "command": [sys.executable, "-u", FIXTURE, mode]}
    if allow is not None:
        result["allow"] = allow
    return result


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def config(self, servers, timeout=1):
        path = Path(self.temp.name) / "config.json"
        path.write_text(json.dumps({"servers": servers, "timeout_seconds": timeout}), encoding="utf-8")
        return load_config(path)

    def ready(self, gateway):
        response = gateway.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}})
        self.assertEqual(response["result"]["protocolVersion"], "2025-11-25")
        self.assertIsNone(gateway.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def call(self, gateway, name, arguments):
        return gateway.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": arguments}})

    def test_persistent_handshake_and_all_pages(self):
        with StdioClient([sys.executable, "-u", FIXTURE], timeout=1) as client:
            client.initialize()
            pid = client.process.pid
            self.assertEqual(len(client.list_tools()), 3)
            result = client.request("tools/call", {"name": "echo", "arguments": {"value": "汉字"}})
            self.assertEqual(client.process.pid, pid)
            self.assertEqual(result["structuredContent"]["arguments"], {"value": "汉字"})
        self.assertIsNotNone(client.process.poll())

    def test_exactly_two_public_tools_and_namespaced_collision(self):
        with Gateway(self.config([server("one", allow=["echo"]), server("two", allow=["echo"])])) as gateway:
            self.ready(gateway)
            listing = gateway.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
            self.assertEqual([tool["name"] for tool in listing["result"]["tools"]], ["discover_tools", "call_tool"])
            found = self.call(gateway, "discover_tools", {"query": "echo"})["result"]["structuredContent"]
            self.assertEqual([tool["id"] for tool in found["tools"]], ["one/echo", "two/echo"])

    def test_default_deny_hides_tools_and_blocks_direct_bypass(self):
        with Gateway(self.config([server()])) as gateway:
            self.ready(gateway)
            self.assertEqual(self.call(gateway, "discover_tools", {"query": ""})["result"]["structuredContent"]["tools"], [])
            self.assertTrue(self.call(gateway, "call_tool", {"tool": "one/echo", "arguments": {}})["result"]["isError"])
            self.assertEqual(self.call(gateway, "echo", {})["error"]["code"], -32602)

    def test_preserves_error_flag_structure_content_and_metadata(self):
        with Gateway(self.config([server(allow=["fail"])])) as gateway:
            self.ready(gateway)
            actual = self.call(gateway, "call_tool", {"tool": "one/fail", "arguments": {"x": 4}})["result"]
            self.assertTrue(actual["isError"])
            self.assertEqual(actual["structuredContent"], {"arguments": {"x": 4}, "ready": True})
            self.assertEqual(actual["content"][1]["type"], "image")
            self.assertEqual(actual["_meta"], {"preserve": True})

    def test_backend_rpc_error_retained_in_error_data(self):
        with Gateway(self.config([server(allow=["rpc_error"])])) as gateway:
            self.ready(gateway)
            error = self.call(gateway, "call_tool", {"tool": "one/rpc_error", "arguments": {}})["error"]
            self.assertEqual(error["data"]["backend_error"], {"code": -32602, "message": "backend rejected", "data": {"detail": 9}})

    def test_timeout_closes_backend_without_retry_other_backend_works(self):
        with Gateway(self.config([server("slow", "timeout", ["echo"]), server("fast", allow=["echo"])], .6)) as gateway:
            self.ready(gateway)
            started = time.monotonic()
            result = self.call(gateway, "call_tool", {"tool": "slow/echo", "arguments": {}})["result"]
            self.assertTrue(result["isError"])
            self.assertIn("timeout", result["content"][0]["text"].lower())
            self.assertLess(time.monotonic() - started, 2.5)
            self.assertIsNotNone(gateway.clients["slow"].process.poll())
            self.assertFalse(self.call(gateway, "call_tool", {"tool": "fast/echo", "arguments": {}})["result"]["isError"])

    def test_backend_exit_returns_error(self):
        with Gateway(self.config([server(mode="exit", allow=["echo"])])) as gateway:
            self.ready(gateway)
            self.assertTrue(self.call(gateway, "call_tool", {"tool": "one/echo", "arguments": {}})["result"]["isError"])

    def test_inherited_stdout_pipe_does_not_make_cleanup_unbounded(self):
        with StdioClient([sys.executable, "-u", FIXTURE, "held_pipe"], timeout=3) as client:
            client.initialize()
            client.timeout = .3
            started = time.monotonic()
            with self.assertRaises(ClientError):
                client.request("tools/call", {"name": "echo", "arguments": {}})
        self.assertLess(time.monotonic() - started, 1.5)

    def test_unterminated_backend_line_is_a_protocol_error(self):
        with StdioClient([sys.executable, "-u", FIXTURE, "partial_line"], timeout=1) as client:
            client.initialize()
            with self.assertRaisesRegex(ClientError, "newline"):
                client.request("tools/call", {"name": "echo", "arguments": {}})

    def test_blocked_write_and_inherited_input_pipe_have_finite_timeout(self):
        with StdioClient([sys.executable, "-u", FIXTURE, "held_input"], timeout=3) as client:
            client.initialize()
            client.list_tools()
            client.timeout = .3
            started = time.monotonic()
            with self.assertRaisesRegex(ClientError, "timeout"):
                client.request("tools/call", {"name": "echo", "arguments": {"large": "x" * (2 * 1024 * 1024)}})
        self.assertLess(time.monotonic() - started, 1.5)

    def test_malformed_stdout_duplicate_tools_and_cursor_loop_fail(self):
        for mode in ("bad_json", "bad_cursor", "duplicate"):
            with self.subTest(mode=mode), self.assertRaises(ClientError):
                with StdioClient([sys.executable, "-u", FIXTURE, mode], timeout=1) as client:
                    client.initialize()
                    client.list_tools()

    def test_backend_ping_is_answered_unsupported_request_rejected(self):
        with StdioClient([sys.executable, "-u", FIXTURE, "requests"], timeout=1) as client:
            client.initialize()
            self.assertEqual(len(client.list_tools()), 3)

    def test_frontend_initialization_order_invalid_requests_and_arguments(self):
        with Gateway(self.config([])) as gateway:
            self.assertEqual(gateway.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["error"]["code"], -32002)
            self.assertEqual(gateway.handle([])["error"]["code"], -32600)
            self.ready(gateway)
            for args in ({"query": 2}, {"query": "x", "limit": True}, {"query": "x", "limit": 21}, {"query": "", "extra": 1}):
                self.assertEqual(self.call(gateway, "discover_tools", args)["error"]["code"], -32602)
            self.assertEqual(self.call(gateway, "call_tool", {"tool": "one/echo", "arguments": []})["error"]["code"], -32602)
            self.assertIsNone(gateway.handle({"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "discover_tools", "arguments": {"query": ""}}}))

    def test_first_tool_page_accepts_absent_empty_null_cursor_and_request_metadata(self):
        with Gateway(self.config([])) as gateway:
            self.ready(gateway)
            request = {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}
            variants = [request, {**request, "params": {}}, {**request, "params": {"cursor": None}},
                        {**request, "params": {"cursor": ""}},
                        {**request, "params": {"cursor": None, "_meta": {"progressToken": "list-3"}}}]
            for variant in variants:
                with self.subTest(request=variant):
                    response = gateway.handle(variant)
                    self.assertIn("result", response)
                    self.assertEqual([tool["name"] for tool in response["result"]["tools"]], ["discover_tools", "call_tool"])
                    self.assertNotIn("nextCursor", response["result"])

    def test_first_tool_page_rejects_unknown_cursor_and_invalid_parameters(self):
        with Gateway(self.config([])) as gateway:
            self.ready(gateway)
            invalid = [{"cursor": "next"}, {"cursor": 0}, {"cursor": False}, {"cursor": []},
                       {"cursor": {}}, {"unexpected": True}, {"_meta": []}, None]
            for params in invalid:
                with self.subTest(params=params):
                    response = gateway.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": params})
                    self.assertEqual(response["error"]["code"], -32602)

    def test_configuration_rejects_shell_strings_duplicates_and_unknown_fields(self):
        invalid = [{"id": "x", "command": "python server.py"}, server("a/b"), {**server(), "allow": "echo"}, {**server(), "allowed": ["echo"]}]
        for entry in invalid:
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                self.config([entry])
        with self.assertRaises(ValueError):
            self.config([server(), server()])
        for timeout in (0, -1, True, float("inf")):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                self.config([], timeout)

    def test_unknown_allow_name_fails_startup(self):
        with self.assertRaises(ValueError):
            with Gateway(self.config([server(allow=["typo"])])):
                pass
