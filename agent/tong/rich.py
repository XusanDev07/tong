"""Formatlangan matn, rasm va hujjatlar. Hammasi yuborishdan oldin qat'iy tekshiriladi: xato bo'lsa hech narsa ketmaydi.

Teglar Telegram Bot API'dagi HTML bilan bir xil. Telethon'niki ishlatilmaydi: u spoiler'ni bilmaydi, xato tegni jim yutadi.
"""
import io
import re
import zipfile
from pathlib import Path

from telethon.helpers import add_surrogate, del_surrogate, strip_text
from telethon.tl import types

ALBUM = 10
PHOTO = 10_000_000
DOCUMENTS = 100_000_000  # hamma fayl birga: ular xotirada turadi
_DOCUMENTS = {".pdf": "application/pdf", ".zip": "application/zip", ".md": "text/markdown"}
_TAG = re.compile(r"<[^<>]*>")
_OPEN = re.compile(r'<(?:(b|i|u|s|tg-spoiler|code|pre|blockquote)|(blockquote) (expandable)|(code) class="language-([\w+#.-]+)"|(a) href="(https?://[^\s"]+)")>')
_CLOSE = re.compile(r"</(b|i|u|s|tg-spoiler|code|pre|blockquote|a)>")
_SIMPLE = {"b": types.MessageEntityBold, "i": types.MessageEntityItalic, "u": types.MessageEntityUnderline, "s": types.MessageEntityStrike,
           "tg-spoiler": types.MessageEntitySpoiler, "code": types.MessageEntityCode}
RULES = ('Mumkin: <b> <i> <u> <s> <tg-spoiler> <code> <pre> <pre><code class="language-python"> <blockquote> <blockquote expandable> '
         '<a href="https://...">. Matndagi < belgisi &lt; deb yoziladi.')


class Bad(ValueError):
    """Xabar yaroqsiz, matni egasiga ko'rsatiladi"""


def _plain(text: str) -> str:
    """Faqat to'rtta belgi: to'liq `unescape` havoladagi `&copy=1` ni ham buzadi"""
    for name, sign in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&amp;", "&")):
        text = text.replace(name, sign)
    return text


def _misplaced(name: str, language: str | None, parents: list[str]) -> bool:
    """Telegram qabul qilmaydigan joylashuv: u bunday stilni jimgina tashlab yuboradi"""
    if language:
        return not parents or parents[-1] != "pre"
    if name in parents or "code" in parents or "pre" in parents:
        return True
    return bool(parents) if name == "blockquote" else name in ("code", "pre") and parents not in ([], ["blockquote"])


def parse(text: str) -> tuple[str, list]:
    """@returns oddiy matn va Telegram belgilari"""
    def wrong(what: str) -> Bad:
        return Bad(f"Format xato: {what}. {RULES}")

    opened, marks, seen, end = [], [], "", 0
    text = add_surrogate(text)  # Telegram joyni UTF-16 bilan sanaydi

    def words(part: str) -> str:
        if "<" in part:
            raise wrong("yolg'iz < belgisi bor")
        return _plain(part)

    for tag in _TAG.finditer(text):
        seen += words(text[end:tag.start()])
        end = tag.end()
        if start := _OPEN.fullmatch(tag[0]):
            name, folded, language, url = start[1] or start[2] or start[4] or start[6], bool(start[3]), start[5], start[7]
            if _misplaced(name, language, [other[0] for other in opened]):
                raise wrong(f"{tag[0][:60]} bu yerda turolmaydi")
            opened.append((name, len(seen), folded, language, url))
        elif close := _CLOSE.fullmatch(tag[0]):
            if not opened or opened[-1][0] != close[1]:
                raise wrong(f"{tag[0]} o'z joyida emas")
            name, at, folded, language, url = opened.pop()
            size = len(seen) - at
            if not seen[at:].strip():
                raise wrong(f"<{name}> ichi bo'sh")
            if language and name == "code":
                opened[-1] = (*opened[-1][:3], language, None)  # til tashqaridagi <pre> ga tegishli
            elif name == "pre":
                marks.append(types.MessageEntityPre(at, size, language or ""))
            elif name == "a":
                marks.append(types.MessageEntityTextUrl(at, size, _plain(del_surrogate(url))))
            elif name == "blockquote":
                marks.append(types.MessageEntityBlockquote(at, size, collapsed=folded or None))
            else:
                marks.append(_SIMPLE[name](at, size))
        else:
            raise wrong(f"{tag[0][:60]} tushunarsiz")
    seen += words(text[end:])
    if opened:
        raise wrong(f"<{opened[-1][0]}> yopilmagan")
    if not seen.strip():
        raise wrong("matn bo'sh")
    marks.sort(key=lambda mark: (mark.offset, -mark.length))
    return del_surrogate(strip_text(seen, marks)), marks


def mime_of(name: str) -> str | None:
    """Hujjat turi. None: rasm"""
    return _DOCUMENTS.get(Path(name).suffix.lower())


def _is_text(data: bytes) -> bool:
    try:
        return bool(data.decode().strip()) and b"\0" not in data
    except UnicodeDecodeError:
        return False


def _named(path: Path, number: int, data: bytes) -> str:
    """Yuboriladigan nom. Turi mazmunidan tekshiriladi: `.png` deb nomlangan kalit fayli ketib qolmasin."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return f"{number}.png"
    if data.startswith(b"\xff\xd8\xff"):
        return f"{number}.jpg"
    kind = path.suffix.lower()
    if (kind == ".pdf" and data.startswith(b"%PDF-") or kind == ".zip" and zipfile.is_zipfile(io.BytesIO(data))
            or kind == ".md" and _is_text(data)):
        return path.name
    wrong = {".pdf": "PDF emas yoki bo'sh", ".zip": "zip emas, bo'sh yoki chala", ".md": "MD ichi matn emas yoki bo'sh", ".png": "Rasm emas yoki bo'sh", ".jpg": "Rasm emas yoki bo'sh",
             ".jpeg": "Rasm emas yoki bo'sh"}.get(kind, "Bu turdagi fayl ketmaydi")
    raise Bad(f"{wrong}: {path}. Faqat PNG, JPEG, PDF, zip va md. Hech narsa yuborilmadi.")


def attachments(paths: list[str]) -> list[io.BytesIO]:
    """Fayllar xotiraga o'qiladi: tekshirilgan narsaning o'zi ketadi. Hammasi rasm yoki hammasi hujjat (PDF, zip, md)."""
    if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
        raise Bad("files fayllar yo'li ro'yxati bo'lishi kerak")
    if len(paths) > ALBUM:
        raise Bad(f"Bitta xabarga {ALBUM} tagacha fayl sig'adi, bu yerda {len(paths)} ta. Hech narsa yuborilmadi.")
    found, total = [], 0
    for number, name in enumerate(paths, 1):
        path = Path(name)
        if not path.is_absolute() or not path.is_file():
            raise Bad(f"Fayl topilmadi: {name}. To'liq yo'li kerak. Hech narsa yuborilmadi.")
        with path.open("rb") as source:
            data = source.read(DOCUMENTS - total + 1)
        total += len(data)
        if total > DOCUMENTS:
            raise Bad(f"Fayllar jami {DOCUMENTS // 1_000_000} MB dan katta. Hech narsa yuborilmadi.")
        file = io.BytesIO(data)
        file.name = _named(path, number, data)
        if not mime_of(file.name) and len(data) > PHOTO:
            raise Bad(f"Rasm 10 MB dan katta: {name}. Hech narsa yuborilmadi.")
        found.append(file)
    if len({mime_of(file.name) is None for file in found}) > 1:
        raise Bad("Rasm va hujjat bitta xabarda birga ketmaydi: Telegram ruxsat bermaydi. Alohida yuboring. Hech narsa yuborilmadi.")
    return found
