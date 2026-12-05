"""Protocol fixture; deliberately bad modes are used by transport tests."""
import json
import subprocess
import sys
import time

mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
ready = False
tools = [
    {"name": name, "description": f"{name} fixture tool", "inputSchema": {"type": "object"}}
    for name in ("echo", "fail", "rpc_error")
]


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


for line in sys.stdin:
    request = json.loads(line)
    method = request.get("method")
    rid = request.get("id")
    params = request.get("params", {})
    if method == "notifications/initialized":
        ready = True
        continue
    if "id" not in request:
        continue
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "fixture", "version": "1"}}
    elif not ready:
        emit({"jsonrpc": "2.0", "id": rid, "error": {"code": -32002, "message": "not initialized"}})
        continue
    elif method == "tools/list":
        if mode == "bad_json":
            print("not json", flush=True)
            continue
        if mode == "requests":
            emit({"jsonrpc": "2.0", "id": "ping", "method": "ping"})
            assert json.loads(sys.stdin.readline())["result"] == {}
            emit({"jsonrpc": "2.0", "id": "sample", "method": "sampling/createMessage"})
            assert json.loads(sys.stdin.readline())["error"]["code"] == -32601
            emit({"jsonrpc": "2.0", "method": "notifications/message", "params": {"data": "log"}})
        if mode == "bad_cursor":
            result = {"tools": [], "nextCursor": "again"}
        elif mode == "duplicate":
            result = {"tools": [tools[0], tools[0]]}
        else:
            result = {"tools": tools[1:]} if params.get("cursor") == "page2" else {"tools": tools[:1], "nextCursor": "page2"}
    elif method == "tools/call":
        if mode == "held_pipe":
            subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            raise SystemExit(7)
        if mode == "partial_line":
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": rid, "result": {"content": []}}))
            sys.stdout.flush()
            raise SystemExit(0)
        if mode == "exit":
            raise SystemExit(7)
        if mode == "timeout":
            time.sleep(3)
        if params["name"] == "rpc_error":
            emit({"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": "backend rejected", "data": {"detail": 9}}})
            continue
        result = {"isError": params["name"] == "fail", "content": [{"type": "text", "text": "fixture"}, {"type": "image", "data": "AA==", "mimeType": "image/png"}], "structuredContent": {"arguments": params.get("arguments"), "ready": ready}, "_meta": {"preserve": True}}
    else:
        result = {}
    emit({"jsonrpc": "2.0", "id": rid, "result": result})
    if mode == "held_input" and method == "tools/list" and params.get("cursor") == "page2":
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
