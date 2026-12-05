"""Sequential MCP stdio client with bounded messages and finite request waits."""

import queue
import subprocess
import threading
import time

from . import __version__
from .audit import compact_bytes, load_json, validate_tools


VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
MAX_MESSAGE_BYTES = 8 * 1024 * 1024


class ClientError(RuntimeError):
    pass


class RemoteError(ClientError):
    def __init__(self, error):
        super().__init__(error["message"])
        self.error = error


class StdioClient:
    def __init__(self, command, *, timeout=10, cwd=None):
        self.command, self.timeout, self.cwd = command, timeout, cwd
        self.process = None
        self.messages = queue.Queue(maxsize=16)
        self.stopped = threading.Event()
        self.next_id = 0
        self.writer = None

    def __enter__(self):
        try:
            self.process = subprocess.Popen(self.command, cwd=self.cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None, shell=False)
        except OSError as exc:
            raise ClientError(f"Cannot start configured backend: {exc}") from exc
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        return self

    def _read(self):
        try:
            while not self.stopped.is_set():
                raw = self.process.stdout.readline(MAX_MESSAGE_BYTES + 1)
                if not raw:
                    value = None
                elif len(raw) > MAX_MESSAGE_BYTES:
                    value = ClientError("Backend message exceeds 8 MiB")
                elif not raw.endswith(b"\n"):
                    value = ClientError("Backend message is missing its newline delimiter")
                else:
                    value = raw
                while not self.stopped.is_set():
                    try:
                        self.messages.put(value, timeout=.1)
                        break
                    except queue.Full:
                        continue
                if value is None or isinstance(value, Exception):
                    return
        except (OSError, ValueError):
            return
        finally:
            self.process.stdout.close()

    def _send(self, message, deadline):
        if self.stopped.is_set() or self.process is None or self.process.poll() is not None:
            raise ClientError("Backend exited or was closed; no automatic restart")
        raw = compact_bytes(message) + b"\n"
        if len(raw) > MAX_MESSAGE_BYTES:
            raise ClientError("Outgoing message exceeds 8 MiB")
        completed = queue.Queue(maxsize=1)

        def write():
            try:
                self.process.stdin.write(raw)
                self.process.stdin.flush()
                completed.put(None)
            except (OSError, ValueError) as exc:
                completed.put(exc)
            finally:
                if self.stopped.is_set():
                    try:
                        self.process.stdin.close()
                    except (OSError, ValueError):
                        pass

        self.writer = threading.Thread(target=write, daemon=True)
        self.writer.start()
        try:
            error = completed.get(timeout=max(0, deadline - time.monotonic()))
        except queue.Empty as exc:
            self._abort()
            raise ClientError("Backend write timeout; call may have occurred; no retry") from exc
        if error is not None:
            raise ClientError(f"Backend pipe closed: {error}")

    def notify(self, method, params=None):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        self._send(message, time.monotonic() + self.timeout)

    def request(self, method, params=None):
        self.next_id += 1
        request_id = self.next_id
        message = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            message["params"] = params
        deadline = time.monotonic() + self.timeout
        try:
            self._send(message, deadline)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ClientError("Backend response timeout; call may have occurred; no retry")
                try:
                    raw = self.messages.get(timeout=remaining)
                except queue.Empty as exc:
                    raise ClientError("Backend response timeout; call may have occurred; no retry") from exc
                if raw is None:
                    raise ClientError("Backend exited or closed stdout")
                if isinstance(raw, Exception):
                    raise raw
                try:
                    response = load_json(raw.decode("utf-8"))
                except (ValueError, UnicodeError) as exc:
                    raise ClientError("Backend sent invalid UTF-8 JSON") from exc
                if not isinstance(response, dict) or response.get("jsonrpc") != "2.0":
                    raise ClientError("Backend sent an invalid JSON-RPC object")
                if "method" in response:
                    if "id" in response:
                        answer = {"jsonrpc": "2.0", "id": response["id"]}
                        answer.update({"result": {}} if response["method"] == "ping" else {"error": {"code": -32601, "message": "Backend-initiated capability is not supported"}})
                        self._send(answer, deadline)
                    continue
                if response.get("id") != request_id or isinstance(response.get("id"), bool):
                    raise ClientError("Backend response has an unexpected request ID")
                if ("result" in response) == ("error" in response):
                    raise ClientError("Backend response needs exactly one result or error")
                if "error" in response:
                    error = response["error"]
                    if (not isinstance(error, dict) or type(error.get("code")) is not int
                            or not isinstance(error.get("message"), str)):
                        raise ClientError("Backend returned an invalid JSON-RPC error")
                    raise RemoteError(error)
                if not isinstance(response["result"], dict):
                    raise ClientError("Backend result must be an object")
                return response["result"]
        except RemoteError:
            raise
        except ClientError:
            self._abort()
            raise

    def initialize(self):
        result = self.request("initialize", {"protocolVersion": VERSIONS[0], "capabilities": {}, "clientInfo": {"name": "mcp-slim", "version": __version__}})
        if (result.get("protocolVersion") not in VERSIONS
                or not isinstance(result.get("capabilities"), dict)
                or not isinstance(result["capabilities"].get("tools"), dict)
                or not isinstance(result.get("serverInfo"), dict)):
            raise ClientError("Backend did not negotiate a supported tools protocol")
        self.notify("notifications/initialized")
        return result

    def list_tools(self):
        tools, cursors, params = [], set(), {}
        for _ in range(1000):
            result = self.request("tools/list", params)
            try:
                tools.extend(validate_tools(result.get("tools")))
                validate_tools(tools)
            except ValueError as exc:
                raise ClientError(str(exc)) from exc
            cursor = result.get("nextCursor")
            if cursor is None:
                return tools
            if not isinstance(cursor, str) or not cursor or cursor in cursors:
                raise ClientError("Invalid or repeated tools/list cursor")
            cursors.add(cursor)
            params = {"cursor": cursor}
        raise ClientError("tools/list exceeded 1000 pages")

    def _abort(self):
        self.stopped.set()
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=2)

    def close(self):
        if self.process is None:
            return
        self.stopped.set()
        if self.writer is not None:
            self.writer.join(timeout=.1)
        if self.writer is None or not self.writer.is_alive():
            try:
                self.process.stdin.close()
            except (OSError, ValueError):
                pass
        try:
            self.process.wait(timeout=.3)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=.3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        self.reader.join(timeout=.5)

    def __exit__(self, *_args):
        self.close()
