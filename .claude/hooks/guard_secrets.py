#!/usr/bin/env python3
"""PreToolUse: maxfiy fayllarni o'qish, yozish va git'ga qo'shishni to'xtatadi.

Bu tasodifiy xatodan himoya, xavfsizlik devori emas: shell buyrug'ini
to'liq tahlil qilmaydi. Asosiy himoya .gitignore.
"""
import json
import os
import re
import sys

SECRET_NAME = re.compile(
    r"^(\.env(\..+)?|.+\.session(-journal)?|credentials|projects\.toml)$"
)
ALLOWED = {".env.example", "projects.example.toml"}
SECRET_DIRS = {".tgcloud", "secrets"}
# Buyruq matnida alohida yo'l sifatida uchraydigan bo'laklar
TOKEN = re.compile(r"[^\s'\"`;|&<>()=]+")


def is_secret(path: str) -> bool:
    parts = [p for p in path.split("/") if p]
    if not parts or parts[-1] in ALLOWED:
        return False
    if SECRET_DIRS & set(parts):
        return True
    name = parts[-1]
    if name == "credentials":
        return False
    return bool(SECRET_NAME.match(name))


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def main() -> None:
    data = json.load(sys.stdin)
    tool, args = data.get("tool_name", ""), data.get("tool_input", {})
    if tool in {"Read", "Edit", "Write", "NotebookEdit"}:
        path = args.get("file_path") or args.get("notebook_path") or ""
        if is_secret(path):
            deny(f"{os.path.basename(path)} maxfiy fayl. Uni egasi o'zi to'ldiradi; "
                 "namuna uchun .env.example ni tahrirlang.")
    elif tool == "Bash":
        command = args.get("command", "")
        if re.search(r"\bgit\s+add\b[^;&|]*\s(-f|--force)\b", command):
            deny("git add -f .gitignore himoyasini chetlab o'tadi. Fayllarni nomma-nom qo'shing.")
        for token in TOKEN.findall(command):
            if is_secret(token):
                deny(f"Buyruqda maxfiy fayl bor: {token}. Qiymatini chatga chiqarmang; "
                     "kerak bo'lsa buyruqni egasi o'zi bajaradi.")


if __name__ == "__main__":
    main()
