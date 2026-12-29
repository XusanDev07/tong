"""Claude'ni fon rejimida, asbobsiz chaqirish: matn kiradi, sxemaga mos JSON chiqadi."""
import asyncio
import json
import os
import shutil
from pathlib import Path

from .config import STATE

_gate = asyncio.Semaphore(2)
LOCAL = Path.home() / ".local/bin"


class ClaudeError(Exception):
    pass


def clean_env(token: str | None = None) -> dict[str, str]:
    """Obuna ishlatilsin (API kalit emas) va ichma-ich sessiya deb o'ylamasin"""
    drop = ("ANTHROPIC_", "CLAUDE")
    env = {key: value for key, value in os.environ.items() if not key.startswith(drop)}
    # Claude Desktop orqali yonganda PATH qisqa bo'lishi mumkin
    if str(LOCAL) not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = os.pathsep.join([str(LOCAL), env.get("PATH", os.defpath)])
    if token:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
    return env


def binary() -> str:
    return shutil.which("claude") or str(LOCAL / "claude")


def read_result(raw: str) -> dict:
    """`verbose` sozlamasida chiqish massiv bo'ladi, oxirgi `result` elementi kerak"""
    try:
        body = json.loads(raw)
    except ValueError as error:
        raise ClaudeError("javob JSON emas") from error
    if isinstance(body, list):
        body = next((item for item in reversed(body) if isinstance(item, dict) and item.get("type") == "result"), {})
    if body.get("is_error") or body.get("subtype") not in (None, "success"):
        raise ClaudeError(str(body.get("result") or body.get("subtype"))[:200])
    return body


async def ask_json(system: Path, stdin: str, schema: dict, *, model: str = "haiku", timeout: float = 120,
                   token: str | None = None) -> dict:
    args = [
        binary(), "-p", "Kiritilgan JSON bo'yicha javob ber.", "--safe-mode", "--tools", "", "--strict-mcp-config",
        "--no-session-persistence", "--model", model, "--system-prompt-file", str(system), "--output-format", "json",
        "--json-schema", json.dumps(schema),
    ]
    async with _gate:
        try:
            process = await asyncio.create_subprocess_exec(
                *args, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                env=clean_env(token), cwd=STATE)
        except OSError as error:
            raise ClaudeError(f"claude ishga tushmadi: {error}") from error
        try:
            out, err = await asyncio.wait_for(process.communicate(stdin.encode()), timeout)
        except (TimeoutError, asyncio.CancelledError) as error:
            process.kill()
            await process.wait()
            if isinstance(error, asyncio.CancelledError):
                raise
            raise ClaudeError(f"{timeout:.0f} soniyada javob bermadi") from error
    if not out.strip():
        raise ClaudeError(err.decode(errors="replace").strip()[:200] or f"kod {process.returncode}")
    answer = read_result(out.decode(errors="replace")).get("structured_output")
    if not isinstance(answer, dict):
        raise ClaudeError("sxemaga mos javob yo'q")
    return answer
