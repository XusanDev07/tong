"""Formatlangan xabar va rasmlar: Telegram'ga aynan nima borishi"""
import io
import zipfile
from types import SimpleNamespace as NS

import pytest
from telethon import TelegramClient, functions, types
from telethon.sessions import MemorySession

from tong import rich
from tong.gateway import Gateway
from tong.names import Target
from tong.when import parse_moment

from .test_agent import NOW, draft, made  # noqa: F401 - pytest fixture

LINK = '😀 <b>Tayyor</b>: <a href="https://git.uz/x_y/205?a=1&copy=2">MR !205</a>, <code>a &lt; b</code>'
def packed() -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("a.txt", "salom")
    return data.getvalue()


PDF, ZIP = b"%PDF-1.7\n" + b"x" * 50, packed()
PNG, JPG = b"\x89PNG\r\n\x1a\n" + b"x" * 50, b"\xff\xd8\xff\xe0" + b"y" * 50


class Client(TelegramClient):
    """Haqiqiy Telethon, faqat tarmoqqa chiqmaydi: tayyor so'rovlar yig'iladi"""
    def __init__(self):
        super().__init__(MemorySession(), 1, "x")
        self.asked, self.uploaded = [], []

    async def __call__(self, request, *_, **__):
        self.asked.append(request)
        if isinstance(request, functions.messages.UploadMediaRequest):
            if isinstance(request.media, types.InputMediaUploadedDocument):
                return types.MessageMediaDocument(document=types.Document(len(self.asked), 1, b"", None, request.media.mime_type, 1, 1, []))
            return types.MessageMediaPhoto(photo=types.Photo(len(self.asked), 1, b"", None, [], 1))
        ids = [item.random_id for item in getattr(request, "multi_media", ())] or [getattr(request, "random_id", 0)]
        return types.Updates([types.UpdateMessageID(5 + n, key) for n, key in enumerate(ids)], [], [], None, 0)

    async def get_input_entity(self, peer):
        return types.InputPeerUser(peer, 0)

    async def upload_file(self, file, **_):
        self.uploaded.append((file.name, file.read()))
        return types.InputFile(1, 1, file.name, "")

    def _get_response_message(self, *_):
        return None


@pytest.fixture
def tg(tmp_path):
    client = Client()
    for number in range(11):
        (tmp_path / f"{number}.dat").write_bytes(JPG if number % 2 else PNG)  # nomi emas, mazmuni muhim
    gateway = Gateway(client, "bot")
    send = lambda text="", when=None, **more: gateway.send({"id": "1", "topic": None, **more}, text, when)  # noqa: E731
    return NS(client=client, gateway=gateway, send=send, path=tmp_path, files=[str(tmp_path / f"{n}.dat") for n in range(11)])


async def test_text(tg):
    await tg.send(LINK, NOW + 3600, format="html")
    sent = tg.client.asked[0]
    assert sent.message == "😀 Tayyor: MR !205, a < b" and sent.schedule_date.timestamp() == NOW + 3600
    # Telegram UTF-16 bilan sanaydi: emoji ikki o'rin oladi
    assert sent.entities == [types.MessageEntityBold(3, 6), types.MessageEntityTextUrl(11, 7, "https://git.uz/x_y/205?a=1&copy=2"), types.MessageEntityCode(20, 5)]
    raw = "*a* first_name [x](y) <b>z</b> &lt;"
    await tg.send(raw)
    assert tg.client.asked[1].message == raw and not tg.client.asked[1].entities
    with pytest.raises(rich.Bad):
        await tg.send("<b>x", format="html")
    assert len(tg.client.asked) == 2


@pytest.mark.parametrize(("text", "mark"), [
    ("<b>matn</b>", types.MessageEntityBold(0, 4)), ("<i>matn</i>", types.MessageEntityItalic(0, 4)),
    ("<u>matn</u>", types.MessageEntityUnderline(0, 4)), ("<s>matn</s>", types.MessageEntityStrike(0, 4)),
    ("<tg-spoiler>matn</tg-spoiler>", types.MessageEntitySpoiler(0, 4)), ("<code>matn</code>", types.MessageEntityCode(0, 4)),
    ("<pre>matn</pre>", types.MessageEntityPre(0, 4, "")), ('<pre><code class="language-python">matn</code></pre>', types.MessageEntityPre(0, 4, "python")),
    ("<blockquote>matn</blockquote>", types.MessageEntityBlockquote(0, 4)),
    ("<blockquote expandable>matn</blockquote>", types.MessageEntityBlockquote(0, 4, collapsed=True)),
    ('<a href="https://x.uz">matn</a>', types.MessageEntityTextUrl(0, 4, "https://x.uz"))])
def test_every_style(text, mark):
    assert rich.parse(text) == ("matn", [mark])


def test_nesting_and_edges():
    text, marks = rich.parse("\n <blockquote><b>a <i>b</i></b> <code>c</code></blockquote> \n")
    assert text == "a b c"
    assert marks == [types.MessageEntityBlockquote(0, 5), types.MessageEntityBold(0, 3), types.MessageEntityItalic(2, 1), types.MessageEntityCode(4, 1)]


@pytest.mark.parametrize("bad", [
    "<b>x", "x</b>", "<b><i>x</b></i>", "a < b", '<a href="https://x.uz>x</a>', '<a href="https://x.uz">x', "<a>x</a>", '<a href="javascript:x">x</a>',
    '<a href="https://x.uz"></a>', "<b> </b>x", "<div>x</div>", "<b>a<b>c</b></b>", "x <b", " ", "<!-- x -->y", "<b><code>x</code></b>",
    "<code><b>x</b></code>", "<blockquote>a<blockquote>b</blockquote></blockquote>", '<code class="language-py">x</code>'])
def test_broken_format_is_refused(bad):
    with pytest.raises(rich.Bad, match="Format xato"):
        rich.parse(bad)


async def test_one_photo(tg):
    await tg.send("<b>Izoh</b>", NOW + 3600, format="html", files=tg.files[:1])
    upload, sent = tg.client.asked
    assert isinstance(upload, functions.messages.UploadMediaRequest) and isinstance(sent, functions.messages.SendMediaRequest)
    assert isinstance(sent.media, types.InputMediaPhoto) and not sent.media.spoiler
    assert (sent.message, sent.entities, sent.schedule_date.timestamp()) == ("Izoh", [types.MessageEntityBold(0, 4)], NOW + 3600)
    assert tg.client.uploaded == [("1.png", PNG)]


@pytest.mark.parametrize("more", [{"format": "html"}, {}])
async def test_album(tg, more):
    text = "<b>Izoh</b> *a*"
    await tg.send(text, NOW + 3600, files=tg.files[:10], **more)
    *_, sent = tg.client.asked
    assert isinstance(sent, functions.messages.SendMultiMediaRequest) and sent.schedule_date.timestamp() == NOW + 3600
    assert len(tg.client.asked) == 11 and all(isinstance(item.media, types.InputMediaPhoto) for item in sent.multi_media)
    assert [item.message for item in sent.multi_media] == ["Izoh *a*" if more else text] + [""] * 9
    assert (sent.multi_media[0].entities or []) == ([types.MessageEntityBold(0, 4)] if more else [])
    assert [name for name, _ in tg.client.uploaded][:2] == ["1.png", "2.jpg"]


async def test_nothing_leaves_when_one_file_is_wrong(tg):
    for name, data in (("secret.png", b"TOKEN=1"), ("empty.png", b""), ("big.png", PNG + b"0" * rich.PHOTO), ("a.pdf", PDF), ("soxta.pdf", b"TOKEN=1"),
                       ("yarim.zip", ZIP[:-30]), ("hujjat.docx", ZIP), ("ikkilik.md", ZIP), ("bosh.md", b" \n")):
        (tg.path / name).write_bytes(data)
    good, at = tg.files[0], lambda name: str(tg.path / name)
    for files, why in (([good, at("secret.png")], "Rasm emas"), ([good, at("empty.png")], "Rasm emas"), ([good, at("a.pdf")], "birga ketmaydi"), ([at("soxta.pdf")], "PDF emas"),
                       ([at("yarim.zip")], "zip emas"), ([at("hujjat.docx")], "Faqat PNG"), ([at("ikkilik.md")], "matn emas"), ([at("bosh.md")], "matn emas"),
                       ([good, at("big.png")], "10 MB"), ([good, at("yoq.png")], "topilmadi"), ([str(tg.path)], "topilmadi"), (["0.dat"], "topilmadi"),
                       (tg.files, "10 tagacha"), (good, "ro'yxati")):
        with pytest.raises(rich.Bad, match=why):
            await tg.send("x", files=files)
    with pytest.raises(rich.Bad, match="1025 belgi"):
        await tg.send("x" * 1025, files=[good])
    assert tg.client.asked == tg.client.uploaded == []
    await tg.send("<b>" + "x" * 1024 + "</b>", format="html", files=[good])  # teglar hisobga kirmaydi
    assert len(tg.client.asked) == 2


async def test_documents(tg, monkeypatch):
    paths = []
    for name, data in (("Hisobot 1.pdf", PDF), ("kod.ZIP", ZIP)):
        (tg.path / name).write_bytes(data)
        paths.append(str(tg.path / name))
    assert await tg.send("<b>Izoh</b>", NOW + 3600, format="html", files=paths[:1]) == 5
    upload, sent = tg.client.asked
    assert (upload.media.mime_type, upload.media.attributes, upload.media.force_file) == ("application/pdf", [types.DocumentAttributeFilename("Hisobot 1.pdf")], True)
    assert isinstance(sent.media, types.InputMediaDocument) and (sent.message, sent.entities) == ("Izoh", [types.MessageEntityBold(0, 4)])
    assert tg.client.uploaded == [("Hisobot 1.pdf", PDF)] and sent.schedule_date.timestamp() == NOW + 3600

    # Hujjatlarda izoh oxirgisining tagida turadi, raqam ham o'shaniki: tahrirlash izohga tushadi
    for more, text, marks in (({"format": "html"}, "Izoh", [types.MessageEntityBold(0, 4)]), ({}, "<b>Izoh</b>", [])):
        assert await tg.send("<b>Izoh</b>", files=paths, **more) == 6
        album = tg.client.asked[-1].multi_media
        assert [item.message for item in album] == ["", text] and (album[1].entities or []) == marks and not album[0].entities
        assert all(isinstance(item.media, types.InputMediaDocument) for item in album)
    assert tg.client.uploaded[-1] == ("kod.ZIP", ZIP)

    (tg.path / "README.md").write_text("# Sarlavha\n\no'zbekcha, кирилл 😀")
    await tg.send(files=[*paths, str(tg.path / "README.md")])
    assert tg.client.asked[-2].media.mime_type == "text/markdown" and tg.client.uploaded[-1][0] == "README.md"

    asked = len(tg.client.asked)
    with pytest.raises(rich.Bad, match="hidden"):
        await tg.send(files=paths, hidden=True)
    monkeypatch.setattr(rich, "DOCUMENTS", len(PDF) + len(ZIP) - 1)
    with pytest.raises(rich.Bad, match="jami"):
        await tg.send(files=paths)
    assert len(tg.client.asked) == asked


async def test_hidden_photos(tg):
    await tg.send(files=tg.files[:1], hidden=True)
    await tg.send(files=tg.files[:2], hidden=True)
    one, album = tg.client.asked[1], tg.client.asked[-1]
    with pytest.raises(rich.Bad, match="tg-spoiler"):
        await tg.send("x", hidden=True)
    assert one.media.spoiler and [item.media.spoiler for item in album.multi_media] == [True, True]


async def test_edit(tg):
    def found(**more):
        return types.Message(id=5, peer_id=types.PeerUser(1), message="eski", **{"out": True, **more})

    async def get_messages(_, ids):
        return tg.message if ids == 5 else None

    tg.client.get_messages = get_messages
    edit = lambda text="yangi", message=5, **more: tg.gateway.edit({"id": "1", "topic": None, **more}, message, text)  # noqa: E731
    tg.message = found()
    await edit("<b>Yangi</b>", format="html")
    await edit("<b>Yangi</b>")
    await edit("x" * 1025)
    first, second, _ = tg.client.asked
    assert isinstance(first, functions.messages.EditMessageRequest) and first.id == 5 and first.media is None
    assert (first.message, first.entities) == ("Yangi", [types.MessageEntityBold(0, 5)])
    assert second.message == "<b>Yangi</b>" and not second.entities

    # Birovning xabari, yo'q raqam, boshqa topik va uzun rasm izohi: so'rov umuman ketmaydi
    with pytest.raises(rich.Bad, match="yo'q"):
        await edit(message=6)
    with pytest.raises(rich.Bad, match="yo'q"):
        await edit(topic=3)
    tg.message = found(out=False)
    with pytest.raises(rich.Bad, match="egasi yozmagan"):
        await edit()
    tg.message = found(media=types.MessageMediaPhoto(photo=types.Photo(1, 1, b"", None, [], 1)))
    with pytest.raises(rich.Bad, match="1025 belgi"):
        await edit("x" * 1025)
    assert len(tg.client.asked) == 3
    await edit("izoh")
    assert tg.client.asked[-1].media is None  # rasm joyida qoladi


async def test_reply(tg):
    where = lambda: (tg.client.asked[-1].reply_to.reply_to_msg_id, tg.client.asked[-1].reply_to.top_msg_id)  # noqa: E731
    await tg.send("x")
    assert tg.client.asked[-1].reply_to is None
    # Topik ichidagi javobda topik ham aytiladi: asl xabar o'chib qolsa ham General'ga tushib ketmaydi
    for files in ([], tg.files[:1], tg.files[:2]):
        for topic, reply, expected in ((246, None, (246, None)), (246, 9, (9, 246)), (1, 9, (9, None)), (None, 9, (9, None))):
            await tg.send("x", files=files, topic=topic, reply=reply)
            assert where() == expected


async def test_reply_only_inside_the_same_topic(tg):
    def found(topic=None):
        reply = types.MessageReplyHeader(reply_to_msg_id=topic, forum_topic=True) if topic else None
        return types.Message(id=9, peer_id=types.PeerUser(1), message="birinchi\nikkinchi", reply_to=reply)

    async def get_messages(_, ids):
        return tg.message if ids == 9 else None

    tg.client.get_messages = get_messages
    tg.gateway.targets = [Target("1", None, "Guruh"), Target("1", 246, "Guruh, Plans")]
    ask = lambda topic, number=9: tg.gateway.replied({"id": "1", "topic": topic}, number)  # noqa: E731
    tg.message = found(246)
    assert await ask(246) == ""  # o'qishga ruxsat yo'q chatning matni chiqmaydi
    tg.gateway.allowed = {"1:246"}
    assert await ask(246) == "Noma'lum: birinchi ikkinchi"
    for topic in (None, 1, 7):
        with pytest.raises(rich.Bad, match=r"boshqa topikda: Guruh, Plans \| 1:246"):
            await ask(topic)
    with pytest.raises(rich.Bad, match="yo'q"):
        await ask(246, 10)
    tg.message = found()
    await ask(None)
    with pytest.raises(rich.Bad, match="boshqa topikda"):
        await ask(246)
    assert tg.client.asked == []


async def test_tool(made, tg):  # noqa: F811
    await made.agent.pull()
    made.agent.ready.set()
    say = lambda text="", **more: made.agent.handle("message_send", {"to": "Bekzod", "text": text, **more})  # noqa: E731
    for text, more in (("<b>x", {"format": "html"}), ("x", {"format": "word"}), ("x", {"files": ["/yoq.png"]}), ("", {})):
        with pytest.raises(ValueError):  # noqa: PT011
            await say(text, **more)
    assert made.gateway.sent == [] and made.api.pushed == []
    assert "Rejalandi" in (await say(LINK, format="html", send_at="2026-12-25 10:00"))["text"]
    assert made.gateway.sent == [("7", LINK, parse_moment("2026-12-25 10:00"))]
    await say("<b>x")
    await say(files=tg.files[:2])
    kept = [{key: row["newDraft"]["target"].get(key) for key in ("format", "files")} for row in made.api.pushed if "newDraft" in row]
    assert kept == [{"format": "html", "files": None}, {"format": None, "files": None}, {"format": None, "files": tg.files[:2]}]
    # Rasm tekshirilgandan keyin yo'qolsa, sababi egasiga aytiladi
    made.gateway.error = rich.Bad("Fayl topilmadi: a.png")
    await made.agent.send(draft())
    assert made.api.pushed[-1]["drafts"][0] == {"id": "d1", "from": "sending", "status": "failed", "error": "Fayl topilmadi: a.png"}
