"""Chatdagi fayllar: ruxsat, nom, zip, rasm"""
import base64
import os
import zipfile
from types import SimpleNamespace as NS

import pytest

from tong import files, mcp_server
from tong.gateway import ChatNotAllowed, Gateway, text_of
from tong.names import Target
from tong.tools import Tools


class Client:
    def __init__(self, *messages):
        self.messages, self.downloads = {m.id: m for m in messages}, 0

    async def get_entity(self, _):
        from telethon import types
        return types.PeerChat(5)

    async def get_messages(self, _, ids):
        return self.messages.get(ids)

    async def download_media(self, message, file):
        self.downloads += 1
        if message.body is None:
            return None
        file.write(message.body)
        return file


def sent(n, name="a.pdf", body=b"%PDF", topic=None, size=None, **more):
    reply = NS(forum_topic=True, reply_to_top_id=None, reply_to_msg_id=topic) if topic else None
    file = NS(name=name, ext=".jpg", size=size or len(body or b"")) if name != "" else None
    return NS(**{"id": n, "file": file, "body": body, "reply_to": reply, "web_preview": None, **more})


def gateway(*messages, allowed=("-5",)):
    made = Gateway(Client(*messages), "bot")
    made.allowed = set(allowed)
    return made


async def test_only_enabled_chat_and_topic(tmp_path):
    made = gateway(sent(1, topic=7), sent(2, topic=8), allowed=("-5:7",))
    assert (await made.download("-5:7", 1, tmp_path)).read_bytes() == b"%PDF"
    with pytest.raises(ValueError, match="bunday raqamli"):
        await made.download("-5:7", 2, tmp_path)
    for ref in ("-5", "-5:8", "-6"):
        with pytest.raises(ChatNotAllowed):
            await made.download(ref, 2, tmp_path)
    assert made.client.downloads == 1


async def test_download_once_and_failures(tmp_path):
    made = gateway(sent(1, "../../.bashrc"), sent(2, ""), sent(3, size=files.MOST + 1), sent(4, None, body=None), sent(6, web_preview=object()))
    path = await made.download("-5", 1, tmp_path)
    assert path == tmp_path / "-5_1" / "bashrc" == await made.download("-5", 1, tmp_path)
    assert made.client.downloads == 1
    for n, why in ((2, "fayl yo'q"), (3, "juda katta"), (4, "olinmadi"), (6, "fayl yo'q"), (99, "raqamli")):
        with pytest.raises(ValueError, match=why):
            await made.download("-5", n, tmp_path)
    assert [item.name for item in (tmp_path / "-5_1").iterdir()] == ["bashrc"] and not list((tmp_path / "-5_4").iterdir())


def test_names():
    assert files.safe_name("Hisobot 3 (yakuniy).pdf", ".pdf") == "Hisobot 3 (yakuniy).pdf"
    assert files.safe_name("Ҳисобот.pdf", None) == "Ҳисобот.pdf"
    assert files.safe_name(None, ".jpg") == files.safe_name("..", ".jpg") == "fayl.jpg"
    assert "/" not in files.safe_name("a\\..\\b\n[x]/c]d.exe", None) and "]" not in files.safe_name("c]d.exe", None)
    document = NS(document=object(), message="qarang", file=NS(name="a.zip", ext=".zip", size=2 * files.MB))
    assert text_of(document) == "[fayl: a.zip, 2.0 MB] qarang"
    assert text_of(NS(photo=object(), web_preview=object(), message="https://x.uz")) == "https://x.uz"


def test_zip(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    pack = folder / "a.zip"
    with zipfile.ZipFile(pack, "w") as made:
        made.writestr("log/xato.txt", "yiqildi")
        made.writestr("../../tashqari.txt", "x")
        made.writestr("/etc/x", "x")
    for _ in range(2):
        text = files.describe(pack)["text"]
    assert "Ichida 3 ta fayl" in text and "log/xato.txt (1 KB)" in text
    assert (folder / "ichi/log/xato.txt").read_text() == "yiqildi"
    assert sorted(item.name for item in tmp_path.iterdir()) == ["in"] and not (tmp_path.parent / "tashqari.txt").exists()
    broken = tmp_path / "b.zip"
    broken.write_bytes(b"PK buzuq")
    assert "ochilmadi" in files.describe(broken)["text"]


def test_huge_zip_is_refused(tmp_path, monkeypatch):
    pack = tmp_path / "a.zip"
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as made:
        made.writestr("nol", b"0" * 5000)
    monkeypatch.setattr(files, "UNPACKED", 4000)
    assert "juda katta" in files.describe(pack)["text"] and not (tmp_path / "ichi").exists()


async def test_image_reaches_claude_and_old_files_go(tmp_path):
    made = gateway(sent(1, None, b"rasm"))
    made.targets = [Target("-5", None, "Guruh")]
    old = tmp_path / "-5_0"
    old.mkdir()
    os.utime(old, (0, 0))
    tools = Tools(made, {}, lambda: files.time.time(), None, tmp_path)
    answer = await tools.call("file_read", {"chat": "Guruh", "message": 1})
    assert answer["mime"] == "image/jpeg" and not old.exists()
    text, image = mcp_server.content(answer)
    assert "fayl.jpg" in text["text"] and image == {"type": "image", "data": base64.b64encode(b"rasm").decode(), "mimeType": "image/jpeg"}
    assert await tools.call("chats_list", {}) == {"text": "Guruh | -5"}
