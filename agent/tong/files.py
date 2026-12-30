"""Chatdagi fayllar: rasm Claude'ga o'zi ko'rinadi, qolgani uchun kompyuterdagi yo'li beriladi, zip ochib qo'yiladi.

Fayl begonadan kelgan: nomi va ichidagisi ishonchsiz. Hech narsa ishga tushirilmaydi, uch kundan keyin o'chiriladi.
"""
import re
import shutil
import time
import zipfile
from pathlib import Path

MB = 1024 * 1024
MOST = 100 * MB
KEEP = 3 * 86400
SHOWN = 3 * MB  # bundan kattasi Claude'ga to'g'ridan-to'g'ri berilmaydi
IMAGES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}
UNPACKED, ENTRIES, LISTED = 300 * MB, 2000, 60


def size_label(size: int) -> str:
    return f"{size / MB:.1f} MB" if size >= MB / 10 else f"{max(1, round(size / 1024))} KB"


def safe_name(name: str | None, ext: str | None) -> str:
    """Papkadan chiqib ketmaydigan oddiy nom"""
    clean = re.sub(r"[^\w.() -]", "_", (name or "").replace("\\", "/").rsplit("/", 1)[-1]).strip(". ")
    return clean[-120:] or f"fayl{ext or ''}"


def drop_old(root: Path, now: float) -> None:
    for folder in root.iterdir() if root.exists() else ():
        if now - folder.stat().st_mtime > KEEP:
            shutil.rmtree(folder, ignore_errors=True)


def unpack(archive: Path) -> str:
    """Zip'ni yoniga ochadi va ichidagilar ro'yxatini qaytaradi"""
    folder = archive.parent / "ichi"
    try:
        with zipfile.ZipFile(archive) as pack:
            entries = [entry for entry in pack.infolist() if not entry.is_dir()]
            if any(entry.flag_bits & 1 for entry in entries):
                return "Zip parol bilan yopilgan, ochilmadi."
            if len(entries) > ENTRIES or sum(entry.file_size for entry in entries) > UNPACKED:
                return "Zip juda katta, ochilmadi."
            if not folder.exists():
                half = archive.parent / f"ichi.{time.monotonic_ns()}"
                pack.extractall(half)  # "../" va mutlaq yo'llarni zipfile o'zi tozalaydi
                half.rename(folder)
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, ValueError):
        return "Zip buzilgan yoki noma'lum turda, ochilmadi."
    found = sorted(path for path in folder.rglob("*") if path.is_file())
    lines = [f"Ichida {len(found)} ta fayl, papkasi: {folder}"]
    lines += [f"{path.relative_to(folder)} ({size_label(path.stat().st_size)})" for path in found[:LISTED]]
    if len(found) > LISTED:
        lines.append(f"[tong] yana {len(found) - LISTED} ta")
    return "\n".join(lines)


def describe(path: Path) -> dict:
    """MCP javobi: matn, rasm bo'lsa uning yo'li va turi ham"""
    size, kind = path.stat().st_size, path.suffix.lower()
    text = f"{path} ({size_label(size)})"
    if kind == ".zip":
        return {"text": f"{text}\n{unpack(path)}\nKeraklisini Read bilan och."}
    if kind in IMAGES and size <= SHOWN:
        return {"text": text, "image": str(path), "mime": IMAGES[kind]}
    return {"text": f"{text}\nRead bilan och."}
