"""Aloqa uzilishi, chala javob va kutilmagan xatolarda hech narsa yo'qolmaydi va qotib qolmaydi"""
import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace as NS

import pytest
from telethon import errors, types

from tong.api import ApiError
from tong.claude import ClaudeError
from tong.gateway import Gateway
from tong.names import Target

from .test_agent import NOW, draft, made  # noqa: F401 - pytest fixture
from .test_read import msg


async def settled(agent):
    await asyncio.gather(*agent.busy.values())


async def test_partial_listing_does_not_drop_chats(made):  # noqa: F811
    made.gateway.complete = False
    await made.agent.turn()
    assert not any("allChats" in row for row in made.api.pushed)
    made.agent.chats_at = 0
    made.gateway.complete = True
    await made.agent.turn()
    assert {"allChats": ["-100"]} in made.api.pushed


async def test_start_survives_a_failed_request(made):  # noqa: F811
    made.api.fail = True
    with pytest.raises(ApiError):
        await made.agent.turn()
    made.api.fail = False
    await made.agent.turn()
    await made.agent.turn()
    assert made.api.pushed[0] == {"started": True} and made.api.pushed.count({"started": True}) == 1


async def test_cursor_passes_messages_of_other_topics(made):  # noqa: F811
    await made.agent.pull()
    made.gateway.messages, made.gateway.scanned = [], 900
    await made.agent.scan()
    assert made.agent.state.cursor("-100") == 900


async def test_one_bad_chat_does_not_block_others(made):  # noqa: F811
    made.api.pull["chats"].append({"id": "-200", "title": "Backend", "via": "account"})
    made.gateway.messages.append(msg(9, "Khusan, tekshir", chat_id="-200", at=NOW - 900, to_me=True))
    good = made.claude.answer

    async def ask(system, text, schema, **_):
        if "Frontend" in text:
            raise ClaudeError("vaqt tugadi")
        return good

    made.agent.ask = ask
    await made.agent.pull()
    await made.agent.scan()
    assert [row["found"][0]["chatId"] for row in made.api.pushed] == ["-200"]
    assert made.agent.state.cursor("-100") == 0


async def test_lost_replies_are_settled_on_next_pull(made):  # noqa: F811
    """Xabar ketdi, lekin bot natijani olmadi: keyingi aylanishda `sent` bo'ladi, qayta yuborilmaydi"""
    call, lost = made.api.call, []

    async def flaky(name, payload):
        if not lost and any(row.get("status") == "sent" for row in payload.get("drafts", [])):
            lost.append(1)
            raise ApiError("INTERNAL", 500, "")
        return await call(name, payload)

    made.agent.api = NS(call=flaky)
    with pytest.raises(ApiError):
        await made.agent.send(draft())
    assert made.api.status["d1"] == "sending"
    made.api.pull["drafts"] = [draft(status="sending")]
    await made.agent.pull()
    await settled(made.agent)
    assert made.api.status["d1"] == "sent" and len(made.gateway.sent) == 1
    made.api.pull["drafts"] = [draft(id="d9", status="sending")]
    await made.agent.pull()
    await settled(made.agent)
    assert made.api.status["d9"] == "failed" and len(made.gateway.sent) == 1


async def test_deleted_report_target_is_ignored(made, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr("tong.loop.STATE", tmp_path)
    made.claude.answer = {"text": "Kecha: ..."}
    made.gateway.targets = [Target("-100", 7, "Frontend, Daily report")]
    made.agent.last = {"reportTarget": {"id": "-100", "topic": 5, "title": "Eski"}}
    done = await made.agent.compose_report({"request": ""}, NOW)
    assert (done["status"], done["target"]["topic"]) == ("ready", 7)


class FakeClient:
    """General topigi: kanalda boshqa topiklarning xabarlari aralash keladi"""

    def __init__(self, rows=(), pages=()):
        self.rows, self.pages = rows, list(pages)

    async def get_entity(self, chat):
        return types.Channel(id=1, title="G", photo=None, date=None, forum=True)

    async def iter_messages(self, entity, **options):
        for row in self.rows[: options["limit"]]:
            yield row

    async def __call__(self, request):
        page = self.pages.pop(0)
        if isinstance(page, Exception):
            raise page
        return NS(topics=page)


def raw(n, topic=None, at=1000):
    reply = NS(forum_topic=True, reply_to_top_id=None, reply_to_msg_id=topic) if topic else None
    return NS(id=n, reply_to=reply, sender=None, out=False, message=f"m{n}", date=datetime.fromtimestamp(at, UTC), mentioned=False)


async def test_read_reports_how_far_it_looked():
    gateway = Gateway(FakeClient([raw(1, 7), raw(2), raw(3, 7), raw(4, 7, at=5000)]), "bot")
    ref = f"-100{1:010d}"
    gateway.allowed = {f"{ref}:1"}
    rows, last = await gateway.read(f"{ref}:1", 0, 100, until=2000)
    assert ([row.message_id for row in rows], last) == ([2], 3)


async def test_topic_listing_knows_when_it_is_incomplete():
    def topic(n):
        row = types.ForumTopic.__new__(types.ForumTopic)
        row.id = row.top_message = n
        row.date = None
        return row

    full = [topic(n) for n in range(99)] + [NS(id=500)]
    gateway = Gateway(FakeClient(pages=[full, [topic(200)]]), "bot")
    assert len(await gateway._topics(None)) == 100 and gateway.complete
    gateway = Gateway(FakeClient(pages=[errors.RPCError(None, "FLOOD", 420)]), "bot")
    assert await gateway._topics(None) == [] and not gateway.complete
