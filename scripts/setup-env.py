#!/usr/bin/env python3
"""Agent sozlamasini to'ldiradi: python3 scripts/setup-env.py

my.telegram.org dagi ikki qiymat, botning username'i va Mini App manzilini so'raydi.
api_hash ekranda ko'rinmaydi. Fayl faqat egasiga ochiq (600).
"""
import getpass
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".env"


def ask(prompt: str, pattern: str, hint: str, hidden: bool = False) -> str:
    while True:
        value = (getpass.getpass(prompt) if hidden else input(prompt)).strip()
        if re.fullmatch(pattern, value):
            return value
        print(f"  Xato: {hint}")


def merge(text: str, values: dict[str, str]) -> str:
    left = dict(values)
    lines = []
    for line in text.splitlines():
        name = line.split("=", 1)[0].strip()
        lines.append(f"{name}={left.pop(name)}" if "=" in line and name in left else line)
    return "\n".join(lines + [f"{k}={v}" for k, v in left.items()]) + "\n"


def main() -> None:
    values = {
        "TONG_TG_API_ID": ask("App api_id: ", r"\d{4,12}", "faqat raqamlar"),
        "TONG_TG_API_HASH": ask("App api_hash (ko'rinmaydi): ", r"[0-9a-f]{32}", "32 ta belgi, 0-9 va a-f", hidden=True),
        "TONG_BOT_USERNAME": ask("Bot username'i (@ siz): ", r"\w{5,32}", "masalan my_tong_bot"),
        "TONG_APP_URL": ask("Mini App manzili: ", r"https://app\d+\.tgcloud\.ai", "https://app<app_id>.tgcloud.ai, oxirida / belgisisiz"),
    }
    source = TARGET if TARGET.exists() else ROOT / ".env.example"
    text = merge(source.read_text(encoding="utf-8"), values)
    os.umask(0o077)
    draft = TARGET.with_name(".env.new")
    draft.write_text(text, encoding="utf-8")
    draft.replace(TARGET)
    print("Saqlandi. Endi: cd agent && uv run tong login")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nBekor qilindi, hech narsa yozilmadi.")
