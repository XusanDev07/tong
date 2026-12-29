"""Daily report qoralamasi: faktlar git va tasklardan, uslub `prompts/daily-report.md` dan."""
import asyncio
import json
import re
from collections.abc import Awaitable, Callable, Iterable
from pathlib import Path

from .config import PROMPTS, Project
from .when import stamp

SCHEMA = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"], "additionalProperties": False}
_DEFAULT = "\n- Til: o'zbekcha, sodda. Har qismda 2-4 qisqa qator, texnik commit tilini odam tushunadigan gapga aylantir.\n"


async def git(path: Path, *args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        "git", "-C", str(path), *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await process.communicate()
    return out.decode(errors="replace").strip() if process.returncode == 0 else ""


async def facts(projects: Iterable[Project], since: int, tasks: list[dict]) -> dict:
    done = {}
    for project in projects:
        email = await git(project.path, "config", "user.email")
        if not email:
            continue
        raw = await git(project.path, "log", "--all", "--no-merges", f"--author={email}", f"--since=@{since}", "--format=%s")
        subjects = list(dict.fromkeys(line for line in raw.splitlines() if line))
        if subjects:
            done[project.name] = subjects[:60]
    return {
        "since": stamp(since), "commits": done,
        "tasks": [{k: task.get(k) for k in ("key", "title", "status", "due")} for task in tasks if task.get("kind") == "task"][:40],
    }


def style(path: Path = PROMPTS / "daily-report.md") -> str:
    """Egasi o'z faylini yozmagan bo'lsa namuna ishlaydi. To'ldirilmagan `<...>` joylar tashlab yuboriladi, fayl o'zgarmaydi"""
    if not path.exists():
        path = path.with_suffix(".example.md")
    text = re.sub(r"<!--.*?-->", "", path.read_text(), flags=re.S)
    kept = [line for line in text.splitlines() if not re.search(r"<[^>\n]+>", line)]
    filled = len(kept) == len(text.splitlines())
    return "\n".join(kept).strip() + ("" if filled else _DEFAULT)


async def draft(ask: Callable[[str, dict], Awaitable[dict]], known: dict, problems: str) -> str:
    answer = await ask(json.dumps({**known, "problems": problems.strip() or None}, ensure_ascii=False), SCHEMA)
    return str(answer.get("text") or "").strip()
