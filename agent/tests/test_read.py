"""O'qish: ruxsat, topik, ism, task ajratish, vaqt"""
import json
from types import SimpleNamespace as NS

import httpx
import pytest

from tong import claude, extract, when
from tong.api import ApiClient, ApiError
from tong.gateway import ChatNotAllowed, Gateway, Msg, reply_of, text_of, topic_of
from tong.names import Target, find, says_name
from tong.state import State


def msg(n=1, text="salom", **more) -> Msg:
    return Msg(**{"chat_id": "-100", "message_id": n, "topic_id": None, "reply_to": None, "sender": "Bekzod", "outgoing": False,
                  "text": text, "at": 1000 + n, "to_me": False, "link": f"https://t.me/c/1/{n}", **more})


async def test_unselected_chat_is_refused():
    gateway = Gateway(None, "bot")
    gateway.allowed = {"-100:7", "-200"}
    for ref in ("-100", "-100:8", "-300", "5"):
        with pytest.raises(ChatNotAllowed):
            await gateway.read(ref, 0, 10, 99)
        with pytest.raises(ChatNotAllowed):
            await gateway.search(ref, "x", 0, 10)
    gateway.opened = {"7"}
    assert gateway.is_allowed("7") and not gateway.is_allowed("5")
    assert gateway.is_allowed("-100", 7) and gateway.is_allowed("-200", 3) and not gateway.is_allowed("-100")


def test_topic_and_reply():
    def message(**reply):
        return NS(reply_to=NS(**{"forum_topic": True, "reply_to_top_id": None, "reply_to_msg_id": None, **reply}) if reply else None)

    plain, answer, none, normal = message(reply_to_msg_id=7), message(reply_to_msg_id=40, reply_to_top_id=7), message(), message(
        forum_topic=False, reply_to_msg_id=9)
    assert [topic_of(m) for m in (plain, answer, none, normal)] == [7, 7, 1, 1]
    assert [reply_of(m, True) for m in (plain, answer, none)] == [None, 40, None]
    assert reply_of(normal, False) == 9


def test_media_is_named():
    assert text_of(NS(voice=object(), document=object(), message="")) == "[ovozli xabar]"
    assert text_of(NS(photo=object(), message="mana")) == "[rasm] mana"
    assert text_of(NS(message="oddiy")) == "oddiy"


def test_own_name_in_text():
    names = ["Khusan", "khusan_dev"]
    assert all(says_name(text, names) for text in ("Khusan qarab yubor", "xusanga ayt", "Хусан, срочно", "@khusan_dev?"))
    assert not any(says_name(text, names) for text in ("husnixat", "Hasan qilsin", ""))


def test_find_people():
    people = [Target("1", None, "Bekzod Aliyev", last_at=5), Target("2", None, "Бекзод Karimov", last_at=9),
              Target("3", None, "Shohruh", "shoh_dev"), Target("4", None, "Frontend"), Target("4", 8, "Frontend, O‘zbekcha")]
    ids = lambda query: [(t.id, t.topic) for t in find(query, people)]  # noqa: E731
    assert ids("Bekzod") == [("2", None), ("1", None)]
    assert ids("bekzod aliyev") == ids("Bekzod Aliyevga") == [("1", None)]
    assert ids("@shoh_dev") == ids("Shoxrux") == ids("shohruhga") == [("3", None)]
    assert ids("Frontend guruhi") == [("4", None)]
    assert ids("o'zbekcha") == [("4", 8)]
    assert ids("Notanish") == ids("") == []


def test_find_own_chat():
    people = [Target("1", None, "Saqlangan xabarlar", own=True), Target("-5", None, "Mebel and Delivery")]
    assert all([t.id for t in find(query, people)] == ["1"] for query in ("me", "Saved Messages", "saqlangan xabarlarga", "o'zimga"))
    assert [t.id for t in find("Mebel", people)] == ["-5"]


async def test_own_chat_is_listed():
    class Client:
        async def iter_dialogs(self, **_):
            for row in ():
                yield row

        async def __call__(self, _):
            return NS(users=[])

    gateway = Gateway(Client(), "bot")
    gateway.me_id = 42
    await gateway.list_chats()
    assert [(t.id, t.own) for t in gateway.targets] == [("42", True)]


def test_batches_and_key():
    assert [len(part) for part in extract.batches([msg(n) for n in range(450)])] == [200, 200, 50]
    assert len(list(extract.batches([msg(n, "x" * 1900) for n in range(50)]))) == 3
    assert extract.find_key("DD-6 ni ko'r") == "DD-6" and extract.find_key("dd6 utf-8") is None


def test_items_are_checked():
    tasks = [{"key": "DD-4", "title": "x"}]
    messages = [msg(1, "DD-6 ni yopib qo'y"), msg(2, outgoing=True), msg(3, "narxni " + "y" * 400)]
    row = lambda n, **more: {"n": n, "kind": "task", "title": "T", "due": None, "same_as": None, **more}  # noqa: E731
    found = extract.read_items({"items": [
        row(1, due="2026-12-30"), row(1), row(2), row(9), row(0), row(3, same_as="DD-4", due="ertaga"), row(3, kind="boshqa")]}, messages, tasks)
    assert [(f["messageId"], f["key"], f["due"]) for f in found] == [(1, "DD-6", "2026-12-30"), (3, "DD-4", None)]
    assert len(found[1]["snippet"]) == 200
    assert extract.read_items({"items": [row(3, same_as="DD-99")]}, messages, tasks)[0]["key"] is None


async def test_claude_is_not_called_for_other_peoples_chat():
    async def ask(*_):
        raise AssertionError

    assert await extract.find_tasks(ask, "c", [], [msg(1), msg(2)], [], [], "2026-12-24") == []


def test_claude_output_shapes():
    good = {"type": "result", "subtype": "success", "structured_output": {"a": 1}}
    assert claude.read_result(json.dumps(good)) == claude.read_result(json.dumps([{"type": "system"}, good])) == good
    for bad in ("xato", "[]", json.dumps({"type": "result", "subtype": "error_max_turns"}), json.dumps({"is_error": True, "result": "Not logged in"})):
        if bad == "[]":
            assert claude.read_result(bad) == {}
            continue
        with pytest.raises(claude.ClaudeError):
            claude.read_result(bad)


def test_state(tmp_path):
    state = State(tmp_path / "s.json")
    state.move("a", 5)
    state.move("a", 3)
    state.move("b", 1)
    state.keep_only({"a"})
    again = State(tmp_path / "s.json")
    assert (again.cursor("a"), again.cursor("b")) == (5, None)
    assert (tmp_path / "s.json").stat().st_mode & 0o777 == 0o600
    (tmp_path / "s.json").write_text("{buzuq")
    assert State(tmp_path / "s.json").cursor("a") is None


def test_time():
    now = when.parse_moment("2026-12-28 09:00")  # dushanba
    assert when.stamp(when.workday_start(now)) == "2026-12-25 00:00"
    assert when.stamp(when.workday_start(when.parse_moment("2026-12-24 02:00"))) == "2026-12-23 00:00"
    assert when.parse_since("24h", now) == now - 86400 and when.parse_since("3d", now) == now - 259200
    assert when.stamp(when.parse_since("2026-12-23", now)) == "2026-12-23 00:00"
    for bad in ("kecha", "", "24"):
        with pytest.raises(ValueError):
            when.parse_since(bad, now)


async def test_api_renews_once_on_401():
    answers, taken = [], []

    async def init_data():
        taken.append(1)
        return "user=x"

    def reply(request):
        status = answers.pop(0)
        return httpx.Response(status, json={"ok": True, "result": {"a": 1}} if status == 200 else {"ok": False, "error_type": "X"})

    api = ApiClient("https://bot", init_data, httpx.AsyncClient(transport=httpx.MockTransport(reply)))
    answers[:] = [200, 401, 200]
    assert await api.call("x") == {"a": 1} == await api.call("x")
    assert len(taken) == 2
    answers[:] = [401, 401]
    with pytest.raises(ApiError, match="401"):
        await api.call("x")
    assert answers == []
