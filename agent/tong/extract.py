"""Xabarlardan "menga aytilgan" ish va savollarni ajratish"""
import json
import re
from collections.abc import Awaitable, Callable, Iterator
from datetime import date

from .gateway import Msg

SNIPPET = 200
SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "n": {"type": "integer", "description": "xabar raqami"},
            "kind": {"enum": ["task", "question"]},
            "title": {"type": "string", "description": "qisqa sarlavha, 80 belgigacha"},
            "due": {"type": ["string", "null"], "description": "YYYY-MM-DD yoki null"},
            "same_as": {"type": ["string", "null"], "description": "ochiq task kaliti yoki null"},
        },
        "required": ["n", "kind", "title", "due", "same_as"],
        "additionalProperties": False,
    }}},
    "required": ["items"],
    "additionalProperties": False,
}
_KEY = re.compile(r"\b[A-Z]{2,10}-\d+\b")


def find_key(text: str) -> str | None:
    found = _KEY.search(text)
    return found.group() if found else None


def batches(messages: list[Msg], max_count: int = 200, max_chars: int = 40_000) -> Iterator[list[Msg]]:
    part: list[Msg] = []
    size = 0
    for message in messages:
        length = min(len(message.text), 2000) + 80
        if part and (len(part) >= max_count or size + length > max_chars):
            yield part
            part, size = [], 0
        part.append(message)
        size += length
    if part:
        yield part


def _due(value) -> str | None:
    try:
        return date.fromisoformat(value).isoformat() if value else None
    except (TypeError, ValueError):
        return None


def prompt_of(title: str, context: list[Msg], messages: list[Msg], open_tasks: list[dict], names: list[str], today: str) -> str:
    def row(message: Msg, n: int | None) -> dict:
        data = {"who": message.sender, "text": message.text[:2000]}
        if n is not None:
            data = {"n": n, **data, "to_me": message.to_me}
        if message.reply_to in place:
            data["reply_to"] = place[message.reply_to]
        return data

    place = {message.message_id: n for n, message in enumerate(messages, 1)}
    return json.dumps({
        "today": today, "me": names, "chat": title,
        "open_tasks": [{"key": task["key"], "title": task["title"]} for task in open_tasks if task.get("key")][:60],
        "earlier": [row(message, None) for message in context],
        "messages": [row(message, n) for n, message in enumerate(messages, 1)],
    }, ensure_ascii=False)


def read_items(answer: dict, messages: list[Msg], open_tasks: list[dict]) -> list[dict]:
    """Faqat berilgan, boshqa odam yozgan xabarga tegishli natija qoladi"""
    keys = {task["key"] for task in open_tasks if task.get("key")}
    found: dict[int, dict] = {}
    for item in answer.get("items") or []:
        n, title = item.get("n"), str(item.get("title") or "").strip()
        if not isinstance(n, int) or not 1 <= n <= len(messages) or not title or item.get("kind") not in ("task", "question"):
            continue
        message = messages[n - 1]
        if message.outgoing or n in found:
            continue
        same = item.get("same_as")
        found[n] = {
            "kind": item["kind"], "chatId": message.chat_id, "messageId": message.message_id, "title": title[:160],
            "asker": message.sender[:80], "due": _due(item.get("due")),
            "key": find_key(message.text) or (same if same in keys else None),
            "link": message.link, "snippet": message.text[:SNIPPET], "at": message.at,
        }
    return list(found.values())


def answered(messages: list[Msg]) -> list[dict]:
    """Egasi javob yozgan xabarlar: ulardagi savol yopiladi"""
    return [{"chatId": m.chat_id, "messageId": m.reply_to} for m in messages if m.outgoing and m.reply_to]


async def find_tasks(ask: Callable[[str, dict], Awaitable[dict]], title: str, context: list[Msg], messages: list[Msg],
                     open_tasks: list[dict], names: list[str], today: str) -> list[dict]:
    """Hech kim egasiga murojaat qilmagan bo'lsa Claude chaqirilmaydi"""
    if not any(message.to_me for message in messages):
        return []
    answer = await ask(prompt_of(title, context, messages, open_tasks, names, today), SCHEMA)
    return read_items(answer, messages, open_tasks)
