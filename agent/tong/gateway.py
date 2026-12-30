"""Telegram bilan yagona eshik. O'qish faqat egasi yoqqan chatlarda, bu yerda bir joyda tekshiriladi."""
import asyncio
import io
import logging
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from telethon import TelegramClient, errors, events, functions, types, utils

from . import rich
from .files import MOST, safe_name, size_label
from .names import Target, says_name

log = logging.getLogger("tong.gateway")
GENERAL = 1
# Sessiya bekor qilingan: qayta ulanishdan foyda yo'q, egasi qayta kirishi kerak
DEAD = (errors.AuthKeyUnregisteredError, errors.AuthKeyDuplicatedError, errors.SessionRevokedError,
        errors.UserDeactivatedError, errors.UserDeactivatedBanError)


_REFUSED = {errors.MessageNotModifiedError: "Xabarda allaqachon shu matn turibdi.",
            errors.MessageEditTimeExpiredError: "Tahrirlash vaqti o'tgan: Telegram eski xabarni o'zgartirishga ruxsat bermaydi."}


def refusal(error: Exception) -> str | None:
    """Egasiga ko'rsatiladigan sabab. None: aloqa uzilgan, natija noma'lum"""
    if isinstance(error, rich.Bad):
        return str(error)
    if known := _REFUSED.get(type(error)):
        return known
    if not type(error).__module__.startswith("telethon.errors") and not isinstance(error, ValueError):
        return None
    name = type(error).__name__
    if name == "BadRequestError":  # Telethon bilmaydigan xato: sababi faqat matnida
        name = getattr(error, "message", name)
    return f"Telegram rad etdi: {name}"


class ChatNotAllowed(Exception):
    pass


class SignedOut(Exception):
    pass


@dataclass(frozen=True)
class Msg:
    chat_id: str
    message_id: int
    topic_id: int | None
    reply_to: int | None
    sender: str
    outgoing: bool
    text: str
    at: int
    to_me: bool
    link: str | None

    def as_dict(self) -> dict:
        return asdict(self)


def init_data_from(url: str) -> str:
    return parse_qs(urlsplit(url).fragment, strict_parsing=True)["tgWebAppData"][0]


def topic_of(message) -> int:
    """Forum xabarining topigi. Belgisi yo'q xabar General'da."""
    reply = message.reply_to
    if not getattr(reply, "forum_topic", False):
        return GENERAL
    return reply.reply_to_top_id or reply.reply_to_msg_id or GENERAL


def reply_of(message, forum: bool) -> int | None:
    """Haqiqiy javob. Topikdagi oddiy xabar ham texnik jihatdan topikka "javob", u hisoblanmaydi."""
    reply = message.reply_to
    target = getattr(reply, "reply_to_msg_id", None)
    if forum and getattr(reply, "forum_topic", False) and not reply.reply_to_top_id:
        return None
    return target


_MEDIA = (("voice", "ovozli xabar"), ("video_note", "video xabar"), ("photo", "rasm"), ("video", "video"),
          ("sticker", "stiker"), ("poll", "so'rovnoma"), ("document", "fayl"))


def text_of(message) -> str:
    # Havolaning ko'rinishi ham rasm bo'lib keladi, lekin uni hech kim tashlamagan
    kind = None if getattr(message, "web_preview", None) else next((label for name, label in _MEDIA if getattr(message, name, None)), None)
    if kind == "fayl" and (file := getattr(message, "file", None)):
        kind = f"fayl: {safe_name(file.name, file.ext)}, {size_label(file.size or 0)}"
    return " ".join(part for part in (f"[{kind}]" if kind else "", message.message or "") if part)


def link_of(entity, message_id: int, topic: int | None) -> str | None:
    if isinstance(entity, types.Channel):
        base = entity.username or f"c/{entity.id}"
        middle = f"/{topic}" if topic and topic != GENERAL else ""
        return f"https://t.me/{base}{middle}/{message_id}"
    username = getattr(entity, "username", None)
    return f"https://t.me/{username}" if isinstance(entity, types.User) and username else None


def split_ref(ref: str) -> tuple[int, int | None]:
    chat, _, topic = ref.partition(":")
    return int(chat), int(topic) if topic else None


class Gateway:
    def __init__(self, client: TelegramClient, bot: str):
        self.client = client
        self.bot = bot
        self.allowed: set[str] = set()
        self.opened: set[str] = set()  # egasi aytgan shaxsiy chatlar: Claude o'qiydi, ish qidirilmaydi
        self.names: list[str] = []
        self.targets: list[Target] = []
        self.me_id = 0
        self.bot_peer = None
        self.bot_id = 0
        self.complete = True
        self.caption = 1024

    async def connect(self) -> None:
        try:
            await self.client.connect()
            if not await self.client.is_user_authorized():
                raise SignedOut
            me = await self.client.get_me()
        except DEAD as error:
            raise SignedOut from error
        self.me_id = me.id
        self.caption = 4096 if me.premium else 1024
        self.names = [name for name in (me.first_name, me.username) if name]
        self.bot_peer = await self.client.get_input_entity(self.bot)
        self.bot_id = self.bot_peer.user_id

    async def init_data(self) -> str:
        view = await self.client(functions.messages.RequestMainWebViewRequest(
            peer=self.bot_peer, bot=self.bot_peer, platform="android"))
        return init_data_from(view.url)

    def on_events(self, wake: Callable[[], None], mentioned: Callable[[], None]) -> None:
        """wake: bot "yozyapti" belgisi yuborsa. mentioned: yoqilgan chatda egasiga gap aytilsa."""
        @self.client.on(events.Raw(types.UpdateUserTyping))
        async def typing(update):
            if update.user_id == self.bot_id:
                wake()

        @self.client.on(events.NewMessage(incoming=True))
        async def message(event):
            if event.is_group and self.is_allowed(str(event.chat_id), topic_of(event.message)) and self._to_me(event.message):
                mentioned()

    # Chatlar ro'yxati

    async def list_chats(self) -> list[dict]:
        """Guruhlar va topiklar (tanlash uchun). Shaxsiy chat nomlari faqat kompyuterda, qabul qiluvchini topishga qoladi."""
        rows: list[dict] = []
        self.complete = True
        targets = [Target(str(self.me_id), None, "Saqlangan xabarlar", last_at=1 << 40, own=True)]
        async for dialog in self.client.iter_dialogs(ignore_migrated=True):
            entity = dialog.entity
            last = int(dialog.date.timestamp()) if dialog.date else 0
            ref = str(dialog.id)
            if isinstance(entity, types.User):
                if not entity.bot and not entity.is_self and not entity.deleted:
                    targets.append(Target(ref, None, utils.get_display_name(entity), entity.username, last))
                continue
            if not dialog.is_group or getattr(entity, "left", False) or getattr(entity, "deactivated", False):
                continue
            title = dialog.name or "Nomsiz guruh"
            forum = bool(getattr(entity, "forum", False))
            rows.append({"id": ref, "parent": None, "title": title, "kind": "group", "lastAt": last})
            targets.append(Target(ref, None, title, getattr(entity, "username", None), last))
            if forum:
                for topic in await self._topics(entity):
                    rows.append({"id": f"{ref}:{topic.id}", "parent": ref, "title": topic.title, "kind": "topic", "lastAt": last})
                    targets.append(Target(ref, topic.id, f"{title}, {topic.title}", None, last))
        known = {target.id for target in targets}
        contacts = await self.client(functions.contacts.GetContactsRequest(hash=0))
        for user in contacts.users:
            if str(user.id) not in known and not user.deleted:
                targets.append(Target(str(user.id), None, utils.get_display_name(user), user.username, 0))
        self.targets = targets
        return rows

    async def _topics(self, entity) -> list:
        """Hammasi olinmasa `complete` o'chadi: ro'yxatda yo'q deb egasi yoqqan topik o'chirib yuborilmasin"""
        found, offset_id, offset_topic, offset_date = [], 0, 0, None
        try:
            for _ in range(30):
                page = await self.client(functions.messages.GetForumTopicsRequest(
                    peer=entity, offset_date=offset_date, offset_id=offset_id, offset_topic=offset_topic, limit=100))
                topics = [topic for topic in page.topics if isinstance(topic, types.ForumTopic)]
                found += topics
                if len(page.topics) < 100:
                    return found
                if not topics:
                    break
                last = topics[-1]
                offset_id, offset_topic, offset_date = last.top_message, last.id, last.date
        except errors.RPCError as error:
            log.warning("topiklar olinmadi: %s", type(error).__name__)
        self.complete = False
        return found

    # O'qish

    def is_allowed(self, chat: str, topic: int | None = None) -> bool:
        return chat in self.allowed or chat in self.opened or (topic is not None and f"{chat}:{topic}" in self.allowed)

    async def _open(self, ref: str):
        chat, topic = split_ref(ref)
        if not self.is_allowed(str(chat), topic):
            raise ChatNotAllowed(ref)
        entity = await self.client.get_entity(chat)
        return entity, topic

    def _to_me(self, message) -> bool:
        return not message.out and bool(message.mentioned or says_name(message.message or "", self.names))

    def _msg(self, message, entity) -> Msg:
        forum = bool(getattr(entity, "forum", False))
        topic = topic_of(message) if forum else None
        sender = message.sender
        return Msg(
            chat_id=str(utils.get_peer_id(entity)), message_id=message.id, topic_id=topic, reply_to=reply_of(message, forum),
            sender="Men" if message.out else (utils.get_display_name(sender) if sender else "Noma'lum"),
            outgoing=bool(message.out), text=text_of(message), at=int(message.date.timestamp()), to_me=self._to_me(message),
            link=link_of(entity, message.id, topic),
        )

    @staticmethod
    def _thread(topic: int | None) -> dict:
        return {"reply_to": topic} if topic and topic != GENERAL else {}

    def _readable(self, message, entity, topic) -> Msg | None:
        if isinstance(message, types.MessageService) or (topic == GENERAL and topic_of(message) != GENERAL):
            return None
        item = self._msg(message, entity)
        return item if item.text else None

    async def _collect(self, entity, topic, **options) -> list[Msg]:
        rows = self.client.iter_messages(entity, **self._thread(topic), **options)
        return [item async for message in rows if (item := self._readable(message, entity, topic))]

    async def read(self, ref: str, after_id: int, limit: int, until: int) -> tuple[list[Msg], int]:
        """`after_id` dan keyin va `until` gacha, eskisidan yangisiga; qayergacha qaralgani ham.

        General topigida orada boshqa topiklarning minglab xabari bo'lishi mumkin: kursor ular ustidan ham o'tishi kerak.
        """
        entity, topic = await self._open(ref)
        found, last = [], after_id
        async for message in self.client.iter_messages(entity, min_id=after_id, limit=limit, reverse=True, **self._thread(topic)):
            if message.date.timestamp() > until:
                break
            last = message.id
            if item := self._readable(message, entity, topic):
                found.append(item)
        return found, last

    async def before(self, ref: str, message_id: int, limit: int) -> list[Msg]:
        """Mazmun uchun oldingi bir necha xabar"""
        entity, topic = await self._open(ref)
        return (await self._collect(entity, topic, max_id=message_id, limit=limit))[::-1]

    async def history(self, ref: str, since: int, limit: int) -> list[Msg]:
        """`since` (unix) dan beri, eng yangilari `limit` tagacha, eskisidan yangisiga"""
        entity, topic = await self._open(ref)
        found: list[Msg] = []
        async for message in self.client.iter_messages(entity, **self._thread(topic)):
            if message.date.timestamp() < since or len(found) >= limit:
                break
            if item := self._readable(message, entity, topic):
                found.append(item)
        return found[::-1]

    async def last_id_before(self, ref: str, since: int) -> int:
        """`since` paytidagi oxirgi xabar ID'si: yangi yoqilgan chat shu yerdan boshlab o'qiladi"""
        entity, topic = await self._open(ref)
        async for message in self.client.iter_messages(
                entity, limit=1, offset_date=datetime.fromtimestamp(since, UTC), **self._thread(topic)):
            return message.id
        return 0

    async def search(self, ref: str, query: str, since: int, limit: int) -> list[Msg]:
        entity, topic = await self._open(ref)
        found = await self._collect(entity, topic, search=query, limit=limit)
        return [item for item in found if item.at >= since][::-1]

    async def download(self, ref: str, message_id: int, root: Path) -> Path:
        """Xabardagi fayl `root` ichidagi alohida papkaga tushadi. Bir marta olingani qayta olinmaydi."""
        entity, topic = await self._open(ref)
        message = await self.client.get_messages(entity, ids=message_id)
        # Raqam butun guruh bo'yicha: faqat topik yoqilgan bo'lsa, boshqa topikning fayli berilmaydi
        if not message or (topic and topic_of(message) != topic):
            raise ValueError("Bu chatda bunday raqamli xabar yo'q.")
        if not message.file or message.web_preview:
            raise ValueError("Bu xabarda fayl yo'q.")
        if (message.file.size or 0) > MOST:
            raise ValueError(f"Fayl juda katta: {size_label(message.file.size)}. Eng ko'pi {size_label(MOST)}.")
        folder = root / f"{utils.get_peer_id(entity)}_{message.id}"
        path = folder / safe_name(message.file.name, message.file.ext)
        if not path.exists():
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            half = folder / f".{time.monotonic_ns()}"
            try:
                with half.open("wb") as file:
                    done = await self.client.download_media(message, file=file)
                if done is None:
                    raise ValueError("Fayl olinmadi. Qayta urinib ko'ring.")
                half.rename(path)
            finally:
                half.unlink(missing_ok=True)
        return path

    # Yuborish: faqat loop.py `approved` qoralama uchun chaqiradi

    def prepare(self, text: str, look: dict) -> tuple[str, list | None, list[io.BytesIO]]:
        """Yuboriladigan narsa: matn, stillar, fayllar. Biror joyi yaroqsiz bo'lsa `rich.Bad`. look: format, files, hidden"""
        files = rich.attachments(look["files"]) if look.get("files") else []
        if look.get("hidden") and (not files or rich.mime_of(files[0].name)):
            raise rich.Bad("hidden faqat rasm uchun. Matnni yashirish: <tg-spoiler>.")
        if not text.strip() and not files:
            raise rich.Bad("Matn bo'sh.")
        marks = None
        if look.get("format") == "html" and text.strip():
            text, marks = rich.parse(text)
        if files and len(text) > self.caption:
            raise rich.Bad(f"Fayl izohi {len(text)} belgi, ko'pi bilan {self.caption} bo'ladi. Hech narsa yuborilmadi.")
        return text, marks, files

    async def _upload(self, entity, file: io.BytesIO, hidden: bool) -> types.InputMediaPhoto | types.InputMediaDocument:
        handle, mime = await self.client.upload_file(file), rich.mime_of(file.name)
        media = types.InputMediaUploadedDocument(handle, mime, [types.DocumentAttributeFilename(file.name)], force_file=True) if mime \
            else types.InputMediaUploadedPhoto(handle)
        ready = await self.client(functions.messages.UploadMediaRequest(entity, media))
        if mime:
            return types.InputMediaDocument(utils.get_input_document(ready.document))
        return types.InputMediaPhoto(utils.get_input_photo(ready.photo), spoiler=hidden or None)

    async def replied(self, target: dict, number: int) -> str:
        """Javob beriladigan xabar aynan shu chat va topikda ekanini tekshiradi. Qaytadi: "kim: matn", o'qishga ruxsat bo'lmasa bo'sh"""
        chat, topic = target["id"], target.get("topic") or GENERAL
        message = await self.client.get_messages(await self.client.get_input_entity(int(chat)), ids=number)
        if not message:
            raise rich.Bad("Bu chatda bunday raqamli xabar yo'q.")
        if (real := topic_of(message)) != topic:
            title = next((f"{t.title} | " for t in self.targets if (t.id, t.topic) == (chat, real)), "")
            raise rich.Bad(f"{number}-xabar boshqa topikda: {title}{chat}:{real}. `to` ga shu topik ref'ini yozing.")
        if not self.is_allowed(chat, real):
            return ""
        who = "Men" if message.out else utils.get_display_name(message.sender) if message.sender else "Noma'lum"
        return " ".join(f"{who}: {text_of(message)}".split())

    @staticmethod
    def _reply_to(topic: int | None, number: int | None) -> types.InputReplyToMessage | None:
        """Topikka oddiy yozish ham texnik jihatdan topikka "javob". Topik ichidagi javobda ikkala raqam ham aytiladi (Telethon buni bilmaydi)"""
        topic = topic if topic != GENERAL else None
        if not number:
            return types.InputReplyToMessage(topic) if topic else None
        return types.InputReplyToMessage(number, top_msg_id=topic)

    async def send(self, target: dict, text: str, schedule: int | None = None) -> int | None:
        """target: `Target.as_dict()` va format, files, hidden, reply"""
        text, marks, files = await asyncio.to_thread(self.prepare, text or "", target)
        entity = await self.client.get_input_entity(int(target["id"]))
        media = [await self._upload(entity, file, bool(target.get("hidden"))) for file in files]
        options = {"reply_to": self._reply_to(target.get("topic"), target.get("reply")),
                   "schedule_date": datetime.fromtimestamp(schedule, UTC) if schedule else None}
        if len(media) > 1:
            # Rasmlarda izoh birinchisida, hujjatlarda oxirgisida: Telegram shunda uni albom tagida ko'rsatadi
            at = len(media) - 1 if isinstance(media[0], types.InputMediaDocument) else 0
            items = [types.InputSingleMedia(item, text if n == at else "", entities=marks if n == at else None) for n, item in enumerate(media)]
            request, key = functions.messages.SendMultiMediaRequest(entity, items, **options), items[at].random_id
        else:
            request = functions.messages.SendMediaRequest(entity, media[0], text, entities=marks, **options) if media \
                else functions.messages.SendMessageRequest(entity, text, entities=marks, **options)
            key = request.random_id
        done = await self.client(request)
        if isinstance(done, types.UpdateShortSentMessage):
            return done.id
        return next((update.id for update in getattr(done, "updates", ()) if isinstance(update, types.UpdateMessageID) and update.random_id == key), None)

    async def edit(self, target: dict, message_id: int, text: str) -> None:
        """Faqat egasining o'z xabari. Matn butunlay almashadi, rasm joyida qoladi."""
        text, marks, _ = self.prepare(text, target)
        entity, topic = await self.client.get_input_entity(int(target["id"])), target.get("topic")
        message = await self.client.get_messages(entity, ids=message_id)
        if not message or (topic and topic_of(message) != topic):
            raise rich.Bad("Bu chatda bunday raqamli xabar yo'q.")
        if not message.out:
            raise rich.Bad("Bu xabarni egasi yozmagan, uni o'zgartirib bo'lmaydi.")
        if message.media and not message.web_preview and len(text) > self.caption:
            raise rich.Bad(f"Fayl izohi {len(text)} belgi, ko'pi bilan {self.caption} bo'ladi.")
        await self.client.edit_message(entity, message_id, text, parse_mode=None, formatting_entities=marks)


def make_client(session: str, api_id: int, api_hash: str) -> TelegramClient:
    return TelegramClient(session, api_id, api_hash, flood_sleep_threshold=120, connection_retries=None, retry_delay=5)

