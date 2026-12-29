"""Claude'dagi MCP server va agent orasidagi mahalliy aloqa: unix soket, har ulanishda bitta JSON qator."""
import asyncio
import contextlib
import json
import os
from collections.abc import Awaitable, Callable
from pathlib import Path

LIMIT = 8 * 1024 * 1024


class AgentOff(Exception):
    pass


async def serve(path: Path, handle: Callable[[str, dict], Awaitable[dict]]) -> asyncio.Server:
    path.unlink(missing_ok=True)

    async def client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            asked = json.loads(await reader.readline())
            try:
                answer = {"ok": True, "result": await handle(asked["method"], asked.get("params") or {})}
            except Exception as error:  # noqa: BLE001 - xato Claude'ga matn bo'lib qaytadi
                answer = {"ok": False, "error": str(error) or type(error).__name__}
            writer.write(json.dumps(answer, ensure_ascii=False).encode() + b"\n")
            await writer.drain()
        except (ValueError, KeyError, ConnectionError):
            pass
        finally:
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()

    old = os.umask(0o177)
    try:
        return await asyncio.start_unix_server(client, str(path), limit=LIMIT)
    finally:
        os.umask(old)


async def request(path: Path, method: str, params: dict | None = None, timeout: float = 60) -> dict:
    try:
        reader, writer = await asyncio.open_unix_connection(str(path), limit=LIMIT)
    except (FileNotFoundError, ConnectionRefusedError) as error:
        raise AgentOff from error
    try:
        writer.write(json.dumps({"method": method, "params": params or {}}).encode() + b"\n")
        await writer.drain()
        line = await asyncio.wait_for(reader.readline(), timeout)
    finally:
        writer.close()
    if not line:
        raise AgentOff
    answer = json.loads(line)
    if not answer["ok"]:
        raise RuntimeError(answer["error"])
    return answer["result"]
