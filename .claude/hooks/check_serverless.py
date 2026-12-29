#!/usr/bin/env python3
"""PostToolUse: tgcloud/ ichidagi JS platforma qoidalariga mosligini tekshiradi.

Platforma npm paketini, .js siz importni va setTimeout'ni qabul qilmaydi;
xato faqat deploy'da chiqadi. Hook uni tahrirdan keyin darhol ko'rsatadi.
"""
import json
import re
import sys
from pathlib import Path

IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)['"]([^'"]+)['"]""")
SDK = re.compile(r"^sdk(/(db|api|fetch|tasks))?$")
PLACES = {"handlers", "endpoints", "tasks", "lib"}


def problems(path: Path) -> list[str]:
    parts = path.parts
    if "tgcloud" not in parts or path.suffix != ".js":
        return []
    root = len(parts) - 1 - parts[::-1].index("tgcloud")
    inside = parts[root + 1:]
    found = []
    if inside != ("schema.js",) and inside[0] not in PLACES:
        found.append("fayl deploy qilinmaydi: joyi handlers/, endpoints/, tasks/, lib/ yoki schema.js")
    # Izohlardagi misollar import hisoblanmasin
    source = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    source = re.sub(r"(^|\s)//.*", "", source)
    for name in IMPORT.findall(source):
        if name.startswith("."):
            if not name.endswith(".js"):
                found.append(f"'{name}' importi .js bilan tugashi kerak")
            depth = len(inside) - 1
            ups = name.split("/").count("..")
            if ups > depth:
                found.append(f"'{name}' tgcloud/ dan tashqariga chiqadi")
        elif not SDK.match(name):
            found.append(f"'{name}': npm paketi ishlamaydi, faqat sdk va o'z modullaringiz")
    for name in ("setTimeout", "setInterval"):
        if re.search(rf"\b{name}\s*\(", source):
            found.append(f"{name} yo'q: kechiktirish uchun tasks.enqueue(..., {{ delay }})")
    if re.search(r"\.references\s*\(|\bforeignKey\s*\(", source):
        found.append("foreign key taqiqlangan: oddiy ustun ishlating")
    return found


def main() -> None:
    raw = json.load(sys.stdin).get("tool_input", {}).get("file_path")
    if not raw or not Path(raw).is_file():
        return
    found = problems(Path(raw))
    if found:
        print(f"{Path(raw).name}: Telegram Serverless qoidasi buzildi:\n- " + "\n- ".join(found),
              file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
