"""MCP protokoli: haqiqiy jarayon, stdin/stdout orqali"""
import json
import subprocess
import sys

from tong import ipc, mcp_server


def test_handshake_and_tools():
    asked = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
             {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
             {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "send", "arguments": {}}}]
    text = "\n".join(json.dumps(row) for row in asked) + "\nbuzuq\n"
    out = subprocess.run([sys.executable, "-m", "tong", "mcp"], input=text, capture_output=True, text=True, timeout=60, check=True).stdout
    rows = {row["id"]: row for row in map(json.loads, out.splitlines())}
    assert rows[1]["result"]["protocolVersion"] == "2025-06-18"
    assert [tool["name"] for tool in rows[2]["result"]["tools"]] == ["chats_list", "chat_read", "chat_search", "file_read", "message_send", "message_edit"]
    assert rows[3]["error"]["code"] == -32601 and rows[4]["result"]["isError"] and rows[None]["error"]["code"] == -32700
    assert len(rows) == 5


async def test_call_starts_a_sleeping_agent(tmp_path, monkeypatch):
    monkeypatch.setattr(mcp_server, "SOCKET", tmp_path / "s.sock")
    monkeypatch.setattr(mcp_server, "ensure_running", lambda: False)
    ask = lambda **args: mcp_server.answer({"id": 1, "method": "tools/call", "params": {"name": "chat_read", "arguments": args}})  # noqa: E731
    assert "ishga tushmadi" in (await ask(chat="x"))["result"]["content"][0]["text"]
    seen = []

    async def handle(method, params):
        seen.append((method, params))
        return {"text": "xabarlar"}

    server = await ipc.serve(tmp_path / "s.sock", handle)
    assert (await ask(chat="x", since=None, evil=1))["result"] == {"content": [{"type": "text", "text": "xabarlar"}], "isError": False}
    assert seen == [("chat_read", {"chat": "x"})]
    server.close()
