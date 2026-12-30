"""MCP toollarining o'zi. Javob ixcham matn: Claude'ning usage'i tejaladi."""
import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path

from . import compose, files as folder_files
from .gateway import GENERAL, Gateway, Msg, refusal
from .names import Target, exact, find
from .when import parse_moment, parse_since, stamp

MOST = 300
LONG = 1500
FOUND = 30
TOPICS = 30
NOTE = "[tong]"  # xabar emas, Tong'ning izohi: doim birinchi ustunda. Xabarning davom qatorlari esa suriladi


def _link(row: Msg, mixed: bool) -> str:
    base = row.link.rsplit("/", 1)[0]
    # Aralash o'qishda bitta topikning havolasi boshqasiga to'g'ri kelmaydi, topiksiz havola esa hammasiga ishlaydi
    return base.rsplit("/", 1)[0] if mixed and row.topic_id not in (None, GENERAL) else base


def listing(title: str, rows: list[Msg], note: str = "", topics: dict[int, str] | None = None) -> str:
    """Sana faqat almashganda, havola bir marta sarlavhada yoziladi. topics: butun forum o'qilganda topiklar nomi"""
    if not rows:
        return f"{title}: bu vaqtda xabar yo'q."
    linked = next((row for row in reversed(rows) if row.link and row.link.endswith(f"/{row.message_id}")), None)
    lines, day = [f"{title}. Havola: {_link(linked, topics is not None)}/<raqam>" if linked else title], None
    if note:
        lines.append(f"{NOTE} {note}")
    names = {row.topic_id: (topics or {}).get(row.topic_id, str(row.topic_id)) for row in rows if topics is not None and row.topic_id}
    if names:
        lines.append(f"{NOTE} Topiklar: " + "; ".join(f"{name} | {rows[0].chat_id}:{topic}" for topic, name in names.items()))
    for row in rows:
        date, clock = stamp(row.at).split()
        if date != day:
            lines.append(f"-- {date}")
            day = date
        reply = f" >{row.reply_to}" if row.reply_to else ""
        topic = f" [{names[row.topic_id]}]" if row.topic_id in names else ""
        first, *rest = row.text[:LONG].splitlines() or [""]
        lines.append(f"{row.message_id}{reply} {clock}{topic} {' '.join(row.sender.split())}: {first}")
        lines += [f"    {line}" if line.strip() else "" for line in rest]
        if len(row.text) > LONG:
            lines.append(f"{NOTE} {row.message_id}-xabar kesildi, to'lig'i {len(row.text)} belgi.")
    return "\n".join(lines)


def check_format(name: str | None) -> None:
    if name not in (None, "html"):
        raise ValueError("format faqat html bo'ladi yoki berilmaydi")


class Tools:
    def __init__(self, gateway: Gateway, titles: dict[str, str], clock: Callable[[], float], deliver: Callable[[dict], Awaitable[dict | None]],
                 folder: Path, last: dict[str, int] | None = None):
        """last: har chatga Tong oxirgi yuborgan xabar raqami"""
        self.gateway, self.titles, self.clock, self.deliver, self.folder, self.last = gateway, titles, clock, deliver, folder, last or {}

    async def call(self, method: str, params: dict) -> dict:
        known = {"chats_list": self.chats, "chat_read": self.read, "chat_search": self.search, "file_read": self.file,
                 "message_send": self.send, "message_edit": self.edit}
        if method not in known:
            raise ValueError("noma'lum so'rov. Tong yangilangan bo'lishi mumkin: Claude sessiyasini qayta oching.")
        answer = await known[method](**params)
        return answer if isinstance(answer, dict) else {"text": answer}

    def places(self) -> list[Target]:
        """Yoqilganlar: id o'rnida ref turadi ('<chat>' yoki '<chat>:<topik>')"""
        full = {f"{t.id}:{t.topic}" if t.topic else t.id: t for t in self.gateway.targets}
        return [Target(ref, None, full[ref].title if ref in full else self.titles.get(ref, ref), last_at=full[ref].last_at if ref in full else 0)
                for ref in sorted(self.gateway.allowed | self.gateway.opened)]

    def resolve(self, chat: str) -> Target:
        places = self.places()
        if not places:
            raise ValueError("Hali birorta chat yoqilmagan. Egasi uni Tong ilovasida, Chatlar sahifasida yoqadi.")
        # Butun guruh yoqilgan bo'lsa, ichidagi topik ham alohida o'qiladi
        inside = [Target(f"{t.id}:{t.topic}", None, t.title) for t in self.gateway.targets if t.topic and t.id in self.gateway.allowed]
        for group in (places, inside):
            found = [place for place in group if place.id == chat] or find(chat, group)
            if len(found) == 1:
                return found[0]
            if found:
                raise ValueError("Bir nechta mos keldi: " + "; ".join(f"{place.title} ({place.id})" for place in found))
        raise ValueError("Topilmadi yoki yoqilmagan. Mavjud: " + "; ".join(place.title for place in places[:20]))

    def topics(self, ref: str) -> dict[int, str]:
        """Guruhning topiklari, oxirgi yozilgani oldinda. Topikning o'zi yoki oddiy guruh so'ralsa bo'sh"""
        group = next((t.title for t in self.gateway.targets if t.ref == ref and not t.topic), "")
        return {t.topic: t.title.removeprefix(f"{group}, ") for t in self.gateway.targets if t.topic and t.id == ref}

    def show(self, place: Target, rows: list[Msg], note: str = "") -> str:
        return listing(place.title, rows, note, None if ":" in place.id else self.topics(place.id))

    async def chats(self) -> str:
        lines = []
        for place in self.places():
            lines.append(f"{place.title} | {place.id}")
            topics = list(self.topics(place.id).items())
            lines += [f"  {name} | {place.id}:{topic}" for topic, name in topics[:TOPICS]]
            if len(topics) > TOPICS:
                lines.append(f"{NOTE} yana {len(topics) - TOPICS} ta topik, nomi bilan ham o'qiladi")
        return "\n".join(lines) or "Hali birorta chat yoqilmagan."

    async def read(self, chat: str, since: str = "24h", limit: int = 100) -> str:
        place = self.resolve(chat)
        most = max(1, min(int(limit), MOST))
        rows = await self.gateway.history(place.id, parse_since(since, self.clock()), most + 1)
        return self.show(place, rows[-most:], f"Eng yangi {most} ta xabar, bundan eskiroqlari ham bor." if len(rows) > most else "")

    async def search(self, query: str, chat: str | None = None, since: str = "30d") -> str:
        start = parse_since(since, self.clock())
        parts = []
        for place in [self.resolve(chat)] if chat else self.places():
            if rows := await self.gateway.search(place.id, query, start, FOUND + 1):
                parts.append(self.show(place, rows[-FOUND:], f"Eng yangi {FOUND} ta topilgani, eskiroqlari ham bor." if len(rows) > FOUND else ""))
        return "\n\n".join(parts) or "Hech narsa topilmadi."

    async def file(self, chat: str, message: int) -> dict:
        place = self.resolve(chat)
        await asyncio.to_thread(folder_files.drop_old, self.folder, self.clock())
        path = await self.gateway.download(place.id, int(message), self.folder)
        return await asyncio.to_thread(folder_files.describe, path)

    def unsure(self, to: str, what: str) -> ValueError:
        names = "; ".join(f"{target.title} | {target.ref}" for target in exact(to, self.gateway.targets) or find(to, self.gateway.targets))
        return ValueError(f"Aniq mos nom yo'q, {what}. Nomzodlar: {names}. Qaysi biri ekanini egasidan so'rang, keyin `to` ga ref yozing.")

    async def send(self, to: str, text: str = "", send_at: str | None = None, format: str | None = None,  # noqa: A002 - tool parametri
                   files: list[str] | None = None, hidden: bool = False, reply_to: int | None = None) -> str:
        check_format(format)
        look = {key: value for key, value in (("format", format), ("files", files), ("hidden", hidden)) if value}
        await asyncio.to_thread(self.gateway.prepare, text, look)
        moment = parse_moment(send_at)
        if moment and moment < self.clock():
            raise ValueError("send_at o'tib ketgan vaqt")
        made = compose.addressed(to, text, moment, self.gateway.targets, bool(files))
        if made["status"] == "failed":
            raise ValueError(made["error"])
        if made["status"] != "approved":
            raise self.unsure(to, "xabar yuborilmadi")
        answered = ""
        if reply_to is not None:
            look["reply"] = int(reply_to)
            try:
                quote = await self.gateway.replied(made["target"], look["reply"])
            except Exception as error:
                raise ValueError(f"{refusal(error) or 'Aloqa uzildi.'} Hech narsa yuborilmadi.") from error
            answered = f" Javob berildi: {look['reply']}" + (f" ({quote[:80]})." if quote else ".")
        # Qoralama bilan birga saqlanadi: agent qayta yonsa ham yo'qolmaydi
        made["target"] |= look
        done = await self.deliver(made)
        if done is None:
            raise ValueError("Ketgan-ketmagani noma'lum. Qayta yubormang, egasi chatdan tekshirsin.")
        if done["status"] != "sent":
            raise ValueError(f"Yuborilmadi. {done['error']}")
        number = f" Xabar raqami: {done['message']}." if done.get("message") else ""
        return f"{'Rejalandi, ' + stamp(moment) + ' da ketadi' if moment else 'Yuborildi'}, kimga: {made['targetTitle']}.{number}{answered}"

    async def edit(self, to: str, text: str, message: int | None = None, format: str | None = None) -> str:  # noqa: A002 - tool parametri
        check_format(format)
        found = exact(to, self.gateway.targets)
        if len(found) != 1:
            if not find(to, self.gateway.targets):
                raise ValueError(f"\"{to[:60]}\" topilmadi.")
            raise self.unsure(to, "hech narsa o'zgarmadi")
        number = int(message or self.last.get(found[0].ref, 0))
        if not number:
            raise ValueError("Bu chatga Tong orqali xabar yuborilmagan, xabar raqami kerak: chat_read qatorining boshida turadi.")
        look = {"format": format} if format else {}
        self.gateway.prepare(text, look)
        try:
            await self.gateway.edit({**found[0].as_dict(), **look}, number, text)
        except Exception as error:
            raise ValueError(refusal(error) or "Aloqa uzildi. O'zgargan-o'zgarmagani noma'lum, qayta urinish xavfsiz.") from error
        return f"Tahrirlandi: {found[0].title}, {number}-xabar."
