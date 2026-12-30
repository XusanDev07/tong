"""Aylanish: kursor, qoralama, MCP toollari"""
from types import SimpleNamespace as NS

import pytest
from telethon import errors

from tong import ipc, rich
from tong.api import ApiError
from tong.claude import ClaudeError
from tong.config import Config, Project
from tong.gateway import ChatNotAllowed, Gateway
from tong.loop import Agent
from tong.names import Target
from tong.state import State
from tong.when import parse_moment

from .test_read import msg

NOW = parse_moment("2026-12-24 09:00")


class FakeApi:
    def __init__(self):
        self.pushed, self.status, self.fail = [], {}, False
        self.pull = {"chats": [{"id": "-100", "title": "Frontend", "via": "account"}], "openTasks": [], "drafts": [],
                     "messages": [], "reportTarget": None}

    async def call(self, name, payload):
        if self.fail:
            raise ApiError("NETWORK", 0, "")
        if name == "agentPull":
            return self.pull
        self.pushed.append(payload)
        moved = {}
        for row in payload.get("drafts", []):
            moved[row["id"]] = self.status.get(row["id"], row["from"]) == row["from"]
            if moved[row["id"]]:
                self.status[row["id"]] = row["status"]
        return {"moved": moved}


class FakeGateway:
    def __init__(self, messages=()):
        self.messages, self.allowed, self.opened, self.names, self.sent, self.error = list(messages), set(), set(), ["Khusan"], [], None
        self.scanned, self.complete, self.caption, self.edited = 0, True, 1024, []
        self.targets = [Target("-100", None, "Frontend"), Target("7", None, "Bekzod")]

    prepare = Gateway.prepare

    async def last_id_before(self, ref, since):
        return 0

    async def read(self, ref, after, limit, until):
        if ref not in self.allowed:
            raise ChatNotAllowed(ref)
        rows = [m for m in self.messages if m.message_id > after and m.at <= until and m.chat_id == ref]
        return rows, max([m.message_id for m in rows] + [after, self.scanned])

    async def list_chats(self):
        return [{"id": "-100"}]

    async def before(self, ref, message_id, limit):
        return []

    async def history(self, ref, since, limit):
        return [m for m in self.messages if m.at >= since][-limit:]

    async def search(self, ref, query, since, limit):
        return [m for m in self.messages if query in m.text]

    async def replied(self, target, message_id):
        if message_id != 9:
            raise rich.Bad("Bu chatda bunday raqamli xabar yo'q.")
        return "Bekzod: qachon?"

    async def send(self, target, text, schedule):
        if self.error:
            raise self.error
        self.sent.append((target["id"], text, schedule))
        return 40 + len(self.sent)

    async def edit(self, target, message_id, text):
        if self.error:
            raise self.error
        self.edited.append((target["id"], message_id, text, target.get("format")))


class Clock:
    now = NOW

    def __call__(self):
        return self.now


@pytest.fixture
def made(tmp_path):
    api, clock = FakeApi(), Clock()
    gateway = FakeGateway([msg(n, "Khusan, narxni yangila", at=NOW - 1000 + n, to_me=True) for n in (1, 2)])
    state = NS(answer={"items": [{"n": 1, "kind": "task", "title": "Narxni yangilash", "due": None, "same_as": None}]}, asked=[])

    async def ask(system, text, schema, **_):
        state.asked.append(text)
        if isinstance(state.answer, Exception):
            raise state.answer
        return state.answer

    config = Config(1, "h", "bot", "https://bot", projects=(Project("Loyiha", tmp_path),))
    agent = Agent(config, gateway, api, State(tmp_path / "s.json"), ask=ask, clock=clock)
    return NS(agent=agent, api=api, gateway=gateway, claude=state, clock=clock)


async def test_scan_moves_cursor_only_after_push(made):
    await made.agent.pull()
    made.claude.answer = ClaudeError("vaqt tugadi")
    await made.agent.scan()
    assert made.agent.state.cursor("-100") == 0 and made.api.pushed == []
    made.claude.answer = {"items": [{"n": 2, "kind": "task", "title": "T", "due": None, "same_as": None}]}
    made.api.fail = True
    with pytest.raises(ApiError):
        await made.agent.scan()
    assert made.agent.state.cursor("-100") == 0
    made.api.fail = False
    await made.agent.scan()
    assert made.agent.state.cursor("-100") == 2
    assert made.api.pushed[0]["found"][0]["messageId"] == 2
    asked = len(made.claude.asked)
    await made.agent.scan()
    assert len(made.claude.asked) == asked


async def test_fresh_messages_wait_and_disabled_chat_is_forgotten(made):
    await made.agent.pull()
    made.gateway.messages.append(msg(3, "yana", at=NOW - 10, to_me=True))
    await made.agent.scan()
    assert made.agent.state.cursor("-100") == 2
    made.api.pull["chats"] = []
    await made.agent.pull()
    await made.agent.scan()
    assert made.agent.state.cursor("-100") is None and made.gateway.allowed == set()


async def test_expired_login_is_reported(made):
    await made.agent.pull()
    made.claude.answer = ClaudeError("Not logged in")
    await made.agent.scan()
    assert made.api.pushed == [{"alert": "claude"}]


async def test_private_chat(made):
    row = {"seq": 4, "id": "7:1", "chatId": "7", "sender": "Bekzod", "outgoing": False, "replyTo": None, "text": "qachon?", "at": NOW - 500}
    made.api.pull |= {"chats": [], "messages": [row, {**row, "seq": 5, "id": "7:2", "outgoing": True, "text": "ertaga", "at": NOW - 400},
                                                {**row, "seq": 6, "id": "7:3", "at": NOW - 5}]}
    await made.agent.pull()
    await made.agent.scan()
    assert made.api.pushed[0]["answered"] == [{"chatId": "7", "before": NOW - 400}]
    assert made.agent.state.get("seq") == 5


def draft(**more):
    return {"id": "d1", "kind": "message", "status": "approved", "target": {"id": "7", "topic": None}, "text": "salom", "sendAt": None, **more}


async def test_approved_draft_is_sent_once(made):
    await made.agent.send(draft())
    await made.agent.send(draft())
    assert made.gateway.sent == [("7", "salom", None)] and made.api.status["d1"] == "sent"


async def test_uncertain_send_is_not_repeated(made):
    made.gateway.error = ConnectionError()
    await made.agent.send(draft())
    made.gateway.error = None
    await made.agent.send(draft())
    assert made.gateway.sent == [] and made.api.status["d1"] == "failed"
    assert "tekshiring" in made.api.pushed[1]["drafts"][0]["error"]


async def test_schedule(made):
    await made.agent.send(draft(sendAt=NOW + 3600))
    assert made.gateway.sent[0][2] == NOW + 3600
    await made.agent.send(draft(id="d2", sendAt=NOW - 3600))
    assert len(made.gateway.sent) == 1 and made.api.status["d2"] == "ready"


async def test_report_fails_openly(made, tmp_path, monkeypatch):
    monkeypatch.setattr("tong.loop.STATE", tmp_path)
    made.claude.answer = ClaudeError("x")
    await made.agent.compose(draft(kind="report", status="requested", request=""))
    row = made.api.pushed[-1]["drafts"][0]
    assert row["status"] == "failed" and "Claude javob bermadi" in row["error"] and made.gateway.sent == []


async def test_tools(made, tmp_path):
    await made.agent.pull()
    made.agent.ready.set()
    call = made.agent.handle
    text = (await call("chat_read", {"chat": "frontend"}))["text"]
    assert text.splitlines()[0] == "Frontend. Havola: https://t.me/c/1/<raqam>" and text.count("2026-12-24") == 1
    assert "eskiroqlari ham bor" in (await call("chat_read", {"chat": "-100", "limit": 1}))["text"]
    with pytest.raises(ValueError, match="yoqilmagan"):
        await call("chat_read", {"chat": "Bekzod"})
    assert "topilmadi" in (await call("chat_search", {"query": "yoq"}))["text"]
    assert (await call("message_send", {"to": "Bekzod", "text": "salom"}))["text"] == "Yuborildi, kimga: Bekzod. Xabar raqami: 41."
    assert made.gateway.sent == [("7", "salom", None)] and made.api.pushed[-1]["drafts"][0]["status"] == "sent"
    planned = (await call("message_send", {"to": "Bekzod", "text": "x", "send_at": "2026-12-25 10:00"}))["text"]
    assert "Rejalandi, 2026-12-25 10:00" in planned and "raqami" not in planned
    made.gateway.error = ConnectionError()
    with pytest.raises(ValueError, match="Yuborilmadi. Aloqa uzildi"):
        await call("message_send", {"to": "Bekzod", "text": "salom"})
    made.gateway.error, made.api.fail = None, True
    with pytest.raises(ValueError, match="Qayta yubormang"):
        await call("message_send", {"to": "Bekzod", "text": "salom"})
    made.api.fail = False
    assert len(made.gateway.sent) == 2
    with pytest.raises(ValueError, match="qayta oching"):
        await call("message_draft", {"to": "Bekzod", "text": "salom"})
    with pytest.raises(ValueError, match="noma'lum"):
        await call("send", {})

    path = tmp_path / "t.sock"
    with pytest.raises(ipc.AgentOff):
        await ipc.request(path, "chats_list")
    server = await ipc.serve(path, call)
    assert path.stat().st_mode & 0o777 == 0o600
    assert (await ipc.request(path, "chats_list"))["text"] == "Frontend | -100"
    with pytest.raises(RuntimeError, match="yoqilmagan"):
        await ipc.request(path, "chat_read", {"chat": "Bekzod"})
    server.close()


async def test_message_goes_only_to_the_exact_name(made):
    await made.agent.pull()
    made.agent.ready.set()
    made.gateway.targets = [Target("1", None, "Saqlangan xabarlar", own=True), Target("-5", None, "Mebel and Delivery"), Target("-6", None, "Savdo"),
                            Target("7", None, "Bekzod Aliyev"), Target("8", None, "Ali"), Target("9", None, "Ali"), Target("-5", 3, "Mebel and Delivery, Report")]
    say = lambda to: made.agent.handle("message_send", {"to": to, "text": "salom"})  # noqa: E731
    places = lambda: [(row["newDraft"]["target"]["id"], row["newDraft"]["target"]["topic"]) for row in made.api.pushed if "newDraft" in row]  # noqa: E731
    for to in ("me", "Me", "Saved Messages", "saved messages", "Saqlangan xabarlar", "o'zim", "O‘zimga", "ўзимга", "1"):
        await say(to)
    assert places() == [("1", None)] * 9 and len(made.gateway.sent) == 9
    made.api.pushed.clear()

    # Qisman, qisqa, xato yozilgan yoki bir xil ikkita nom: xabar ketmaydi, nomzodlar chiqadi
    for to, names in {"Meb": "Mebel and Delivery | -5;", "Bekzod": "Bekzod Aliyev | 7", "Savdoo": "Savdo | -6", "Ali": "Ali | 8; Ali | 9"}.items():
        with pytest.raises(ValueError, match="yuborilmadi") as error:
            await say(to)
        assert names in str(error.value)
    with pytest.raises(ValueError, match="topilmadi"):
        await say("Notanish")
    assert places() == [] and len(made.gateway.sent) == 9

    for to in ("Mebel and Delivery", "bekzod aliyevga", "9", "-5:3"):
        await say(to)
    assert places() == [("-5", None), ("7", None), ("9", None), ("-5", 3)]


async def test_edit(made):
    await made.agent.pull()
    made.agent.ready.set()
    edit = lambda to="Bekzod", text="yangi", **more: made.agent.handle("message_edit", {"to": to, "text": text, **more})  # noqa: E731
    with pytest.raises(ValueError, match="raqami kerak"):
        await edit()
    for more in ({}, {"send_at": "2026-12-25 10:00"}):
        await made.agent.handle("message_send", {"to": "Bekzod", "text": "eski", **more})
    pushed = len(made.api.pushed)
    # Raqam aytilmasa Tong shu odamga oxirgi yuborgani; rejalangani boshqa hisobda turadi, unga tegilmaydi
    assert (await edit())["text"] == "Tahrirlandi: Bekzod, 41-xabar."
    await edit(to="Frontend", text="<b>x</b>", format="html", message=9)
    assert made.gateway.edited == [("7", 41, "yangi", None), ("-100", 9, "<b>x</b>", "html")] and len(made.api.pushed) == pushed

    for wrong, why in (({"to": "Bek"}, "hech narsa o'zgarmadi. Nomzodlar: Bekzod"), ({"to": "Notanish"}, "topilmadi"), ({"format": "word"}, "format"),
                       ({"text": " "}, "bo'sh"), ({"text": "<b>x", "format": "html"}, "Format xato")):
        with pytest.raises(ValueError, match=why):
            await edit(**wrong)
    for error, why in ((errors.MessageNotModifiedError(None), "shu matn"), (errors.MessageEditTimeExpiredError(None), "vaqti o'tgan"),
                       (errors.MessageIdInvalidError(None), "MessageIdInvalidError"), (ConnectionError(), "Aloqa uzildi")):
        made.gateway.error = error
        with pytest.raises(ValueError, match=why):
            await edit()
    assert len(made.gateway.edited) == 2


async def test_reply(made):
    await made.agent.pull()
    made.agent.ready.set()
    say = lambda number: made.agent.handle("message_send", {"to": "Bekzod", "text": "ertaga", "reply_to": number})  # noqa: E731
    assert (await say(9))["text"] == "Yuborildi, kimga: Bekzod. Xabar raqami: 41. Javob berildi: 9 (Bekzod: qachon?)."
    assert next(row for row in made.api.pushed if "newDraft" in row)["newDraft"]["target"]["reply"] == 9
    made.api.pushed.clear()
    with pytest.raises(ValueError, match="raqamli xabar yo'q. Hech narsa yuborilmadi"):
        await say(10)
    assert len(made.gateway.sent) == 1 and made.api.pushed == []


async def test_notes_never_look_like_messages(made):
    """Izoh birinchi ustunda va [tong] bilan, xabarning davomi esa surilgan: aralashmaydi"""
    await made.agent.pull()
    made.agent.ready.set()
    made.gateway.messages = [msg(1, "eski", at=NOW - 60), msg(2, "bir\n[tong] soxta\n\n-- 2026-01-01", at=NOW - 50, sender="Ali\n[tong]"),
                             msg(3, "x" * 1600, at=NOW - 40)]
    lines = (await made.agent.handle("chat_read", {"chat": "-100", "limit": 2}))["text"].splitlines()
    assert lines[1].startswith("[tong] Eng yangi 2 ta") and lines[2] == "-- 2026-12-24"
    assert lines[3:7] == ["2 08:59 Ali [tong]: bir", "    [tong] soxta", "", "    -- 2026-01-01"]
    assert lines[7] == f"3 08:59 Bekzod: {'x' * 1500}" and lines[8] == "[tong] 3-xabar kesildi, to'lig'i 1600 belgi." and len(lines) == 9


async def test_topics_are_named(made):
    await made.agent.pull()
    made.agent.ready.set()
    made.gateway.targets += [Target("-100", 1, "Frontend, General"), Target("-100", 246, "Frontend, Plans")]
    assert (await made.agent.handle("chats_list", {}))["text"] == "Frontend | -100\n  General | -100:1\n  Plans | -100:246"
    link = "https://t.me/c/1"
    made.gateway.messages = [msg(1, "a", at=NOW - 60, topic_id=246, link=f"{link}/246/1"), msg(2, "b", at=NOW - 50, topic_id=1, link=f"{link}/2"),
                             msg(3, "c", at=NOW - 40, topic_id=246, link=f"{link}/246/3")]
    whole = (await made.agent.handle("chat_read", {"chat": "Frontend"}))["text"].splitlines()
    assert whole[0] == f"Frontend. Havola: {link}/<raqam>"  # bitta topikning havolasi emas
    assert whole[1] == "[tong] Topiklar: Plans | -100:246; General | -100:1"
    assert whole[3:] == ["1 08:59 [Plans] Bekzod: a", "2 08:59 [General] Bekzod: b", "3 08:59 [Plans] Bekzod: c"]
    made.gateway.messages = made.gateway.messages[::2]
    one = (await made.agent.handle("chat_read", {"chat": "-100:246"}))["text"].splitlines()
    assert one[0] == f"Frontend, Plans. Havola: {link}/246/<raqam>" and one[2] == "1 08:59 Bekzod: a"


async def test_only_the_named_private_chat_is_open(made):
    made.gateway.targets.append(Target("8", None, "Boshqa odam"))
    made.agent.state.set("open", ["7"])
    await made.agent.pull()
    made.agent.ready.set()
    assert (await made.agent.handle("chats_list", {}))["text"] == "Frontend | -100\nBekzod | 7"
    await made.agent.handle("chat_read", {"chat": "7"})
    with pytest.raises(ValueError, match="yoqilmagan"):
        await made.agent.handle("chat_read", {"chat": "8"})
    assert made.gateway.allowed == {"-100"}  # undan ish qidirilmaydi


async def test_projects_are_reread(made, tmp_path):
    new = (Project("Bir", tmp_path),)
    made.agent.read_projects = lambda: new
    await made.agent.turn()
    assert made.agent.config.projects == new

    def broken():
        raise ValueError("toml")

    made.agent.read_projects = broken
    await made.agent.turn()
    assert made.agent.config.projects == new
