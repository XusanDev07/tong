"""Agent: bot bilan bitta aylanish. Bot nima qilishni aytadi, agent bajarib natijani qaytaradi."""
import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import replace
from functools import partial

from . import claude, extract, report
from .api import ApiClient, ApiError
from .claude import ClaudeError
from .config import PROMPTS, SOCKET, STATE, Config, Project
from .gateway import DEAD, ChatNotAllowed, Gateway, Msg, refusal
from .ipc import serve
from .life import claude_open
from .names import Target
from .state import State
from .tools import Tools
from .when import local, workday_start

log = logging.getLogger("tong")
PULL = 60
SCAN = 15 * 60
SETTLE = 120  # gap bir necha xabarga bo'linadi: oxirigacha yozib bo'lishini kutamiz
CHATS = 6 * 3600
DAY = 86400
READ = 1000
LATE = 120


class Agent:
    def __init__(self, config: Config, gateway: Gateway, api: ApiClient, state: State,
                 ask: Callable[..., Awaitable[dict]] = claude.ask_json, clock: Callable[[], float] = time.time,
                 projects: Callable[[], tuple[Project, ...]] | None = None):
        self.config, self.gateway, self.api, self.state, self.clock = config, gateway, api, state, clock
        self.ask = partial(ask, token=config.claude_token)
        self.read_projects = projects or (lambda: config.projects)
        self.started = False
        self.results: dict[str, dict] = {}  # yuborilgan, lekin natijasi botga yetgani noma'lum xabarlar
        self.wake = asyncio.Event()
        self.ready = asyncio.Event()
        self.busy: dict[str, asyncio.Task] = {}
        self.last: dict = {}
        self.titles: dict[str, str] = {}
        self.scan_at = 0.0
        self.chats_at = 0.0

    # Asosiy aylanish

    async def run(self) -> None:
        server = await serve(SOCKET, self.handle)
        try:
            await self.gateway.connect()
            self.gateway.on_events(self.wake.set, self.mentioned)
            log.info("ulandi")
            seen_claude = self.clock()
            while True:
                self.wake.clear()
                try:
                    await self.turn()
                    self.ready.set()
                except ApiError as error:
                    log.warning("bot: %s", error)
                except DEAD:
                    raise
                except Exception:
                    log.exception("aylanishda xato")
                if claude_open():
                    seen_claude = self.clock()
                elif self.clock() - seen_claude > 180:
                    log.info("Claude yopildi, agent ham to'xtaydi")
                    return
                try:
                    await asyncio.wait_for(self.wake.wait(), PULL)
                except TimeoutError:
                    pass
        finally:
            server.close()
            SOCKET.unlink(missing_ok=True)
            await self.gateway.client.disconnect()

    async def turn(self) -> None:
        if not self.started:
            await self.push({"started": True})
            self.started = True
        if self.clock() - self.chats_at > CHATS:
            rows = await self.gateway.list_chats()
            for at in range(0, len(rows), 100):
                await self.push({"chats": rows[at:at + 100]})
            if self.gateway.complete:
                await self.push({"allChats": [row["id"] for row in rows]})
            self.chats_at = self.clock()
        self.check_projects()
        await self.pull()
        if self.clock() >= self.scan_at and "scan" not in self.busy:
            self.scan_at = self.clock() + SCAN
            self.start("scan", self.scan())

    def check_projects(self) -> None:
        """Egasi loyiha faylini o'zgartirsa, agentni qayta yoqish shart emas"""
        try:
            self.config = replace(self.config, projects=self.read_projects())
        except (ValueError, KeyError, TypeError) as error:
            log.warning("loyihalar fayli noto'g'ri: %s", error)

    async def pull(self) -> None:
        self.last = await self.api.call("agentPull", {"afterSeq": self.state.get("seq", 0)})
        allowed = {chat["id"] for chat in self.last["chats"] if chat["via"] == "account"}
        self.titles = {chat["id"]: chat["title"] for chat in self.last["chats"]}
        if allowed - self.gateway.allowed:
            self.scan_at = 0
        self.gateway.allowed = allowed
        self.gateway.opened = set(self.state.get("open", []))
        self.state.keep_only(allowed)
        for draft in self.last["drafts"]:
            name = f"draft:{draft['id']}"
            if name not in self.busy:
                self.start(name, {"requested": self.compose, "approved": self.send, "sending": self.settle_draft}[draft["status"]](draft))

    def start(self, name: str, work: Awaitable) -> None:
        async def guard() -> None:
            try:
                await work
            except (ApiError, ClaudeError) as error:
                log.warning("%s: %s", name.split(":")[0], error)
            except Exception:
                log.exception(name.split(":")[0])
            finally:
                self.busy.pop(name, None)

        self.busy[name] = asyncio.create_task(guard())

    async def push(self, payload: dict) -> dict:
        return await self.api.call("agentPush", payload)

    def mentioned(self) -> None:
        self.scan_at = min(self.scan_at, self.clock() + SETTLE + 10)

    async def _ask(self, prompt: str, text: str, schema: dict) -> dict:
        return await self.ask(PROMPTS / prompt, text, schema)

    async def claude_failed(self, error: ClaudeError) -> bool:
        """Kirish eskirgan bo'lsa egasiga aytiladi va qolgan chatlar ham urinilmaydi (True)"""
        log.warning("claude: %s", error)
        signed_out = any(word in str(error).lower() for word in ("login", "logged", "authenticat", "oauth", "api key"))
        if signed_out:
            await self.push({"alert": "claude"})
        return signed_out

    # Chatlardan tasklar

    async def scan(self) -> None:
        for ref in sorted(self.gateway.allowed):
            chat, _, topic = ref.partition(":")
            if topic and chat in self.gateway.allowed:
                continue
            try:
                await self.scan_chat(ref)
            except ChatNotAllowed:
                continue
            except ClaudeError as error:
                if await self.claude_failed(error):
                    return
            except (ApiError, *DEAD):
                raise
            except Exception:
                log.exception("chat o'qilmadi")
        await self.scan_private()

    async def scan_chat(self, ref: str) -> None:
        now = self.clock()
        cursor = self.state.cursor(ref)
        if cursor is None:
            cursor = await self.gateway.last_id_before(ref, int(now) - DAY)
            self.state.move(ref, cursor)
        messages, looked = await self.gateway.read(ref, cursor, READ, int(now) - SETTLE)
        context = await self.gateway.before(ref, messages[0].message_id, 10) if any(m.to_me for m in messages) else []
        for part in extract.batches(messages):
            await self.analyse(self.titles.get(ref, ""), context, part)
            # Natija botga yetgandan keyingina siljiydi: yiqilsa, keyingi safar shu joydan qayta o'qiladi
            self.state.move(ref, part[-1].message_id)
            context = part[-10:]
        if looked > cursor:
            self.state.move(ref, looked)

    async def scan_private(self) -> None:
        """Secretary Mode'dagi shaxsiy chatlar: xabarlarni bot yig'adi"""
        now, seq = self.clock(), self.state.get("seq", 0)
        rows = []
        for row in self.last.get("messages", []):
            if row["at"] > now - SETTLE:
                break
            if row["seq"] > seq:
                rows.append(row)
        if not rows:
            return
        groups: dict[str, list[Msg]] = {}
        for row in rows:
            groups.setdefault(row["chatId"], []).append(Msg(
                chat_id=row["chatId"], message_id=int(row["id"].split(":")[1]), topic_id=None, reply_to=row["replyTo"],
                sender="Men" if row["outgoing"] else row["sender"] or "Noma'lum", outgoing=row["outgoing"], text=row["text"],
                at=row["at"], to_me=not row["outgoing"], link=None))
        try:
            for chat, messages in groups.items():
                await self.analyse(self.titles.get(chat, ""), [], messages, private=True)
        except ClaudeError as error:
            await self.claude_failed(error)
            return
        self.state.set("seq", rows[-1]["seq"])

    async def analyse(self, title: str, context: list[Msg], messages: list[Msg], private: bool = False) -> None:
        today = local(self.clock()).strftime("%Y-%m-%d")
        found = await extract.find_tasks(partial(self._ask, "extract-tasks.md"), title, context, messages,
                                         self.last.get("openTasks", []), self.gateway.names, today)
        closed = extract.answered(messages)
        last = max((m.at for m in messages if m.outgoing), default=0) if private else 0
        if last:
            # Shaxsiy chatda egasi keyin nimadir yozgan bo'lsa, oldingi savollar javob olgan hisoblanadi
            closed.append({"chatId": messages[0].chat_id, "before": last})
        if found or closed:
            await self.push({"found": found, "answered": closed})

    # Xabar yuborish

    async def compose(self, draft: dict) -> None:
        now = self.clock()
        try:
            done = await self.compose_report(draft, now)
        except ClaudeError as error:
            await self.claude_failed(error)
            done = {"status": "failed", "error": "Claude javob bermadi. Birozdan keyin qayta urining."}
        await self.move_draft(draft["id"], "requested", done)

    async def compose_report(self, draft: dict, now: float) -> dict:
        known = await report.facts(self.config.projects, workday_start(now), self.last.get("openTasks", []))
        style = STATE / "daily-report.md"
        style.write_text(report.style())
        text = await report.draft(lambda asked, schema: self.ask(style, asked, schema, model="sonnet"), known, draft["request"])
        if not text:
            return {"status": "failed", "error": "Claude report tuza olmadi. Qayta urining."}
        known_places = {(t.id, t.topic) for t in self.gateway.targets}
        target = self.last.get("reportTarget")
        if target and (target["id"], target.get("topic")) not in known_places:
            target = None  # topik o'chirilgan
        places = [target] if target else [t.as_dict() for t in self.gateway.targets if t.topic and "report" in t.title.lower()]
        if len(places) == 1:
            return {"status": "ready", "text": text, "target": places[0], "targetTitle": places[0]["title"]}
        if places:
            return {"status": "choose", "text": text, "choices": places[:6]}
        return {"status": "failed", "text": text, "error": "Nomida \"report\" bo'lgan topik topilmadi."}

    async def move_draft(self, draft_id: str, before: str, change: dict) -> bool:
        answer = await self.push({"drafts": [{"id": draft_id, "from": before, **change}]})
        return bool(answer.get("moved", {}).get(draft_id))

    async def send(self, draft: dict) -> dict | None:
        """@returns natija: `sent` (raqami bilan) yoki `failed`. None: bu safar yuborilmadi"""
        now, when = self.clock(), draft["sendAt"]
        if when and when < now - LATE:
            await self.move_draft(draft["id"], "approved", {
                "status": "ready", "sendAt": None, "error": "Aytilgan vaqt o'tib ketdi. Hozir yuboraymi?"})
            return None
        # `sending` ga bir marta o'tadi: ikki marta bosilgan tugma yoki qayta ishga tushish ikkinchi xabar yubormaydi
        if not await self.move_draft(draft["id"], "approved", {"status": "sending"}):
            return None
        later, number = when if when and when > now + 15 else None, None
        try:
            number = await self.gateway.send(draft["target"], draft["text"], later)
        except Exception as error:  # noqa: BLE001 - har qanday natija egasiga aytiladi
            text = refusal(error) or "Aloqa uzildi. Ketgan-ketmaganini chatdan tekshiring."
            log.warning("yuborilmadi: %s %s", type(error).__name__, getattr(error, "message", ""))
            self.results[draft["id"]] = {"status": "failed", "error": text}
        else:
            self.results[draft["id"]] = {"status": "sent", "error": None}
        # Rejalangan xabarning raqami boshqa hisobda: ketganda o'zgaradi
        done = {**self.results[draft["id"]], "message": None if later else number}
        await self.settle_draft(draft)
        return done

    async def settle_draft(self, draft: dict) -> None:
        """Natijani botga yetkazish. Javob yo'qolsa keyingi aylanish yana shu yerga keladi, xabarning o'zi takrorlanmaydi."""
        unsure = {"status": "failed", "error": "Aloqa uzildi. Ketgan-ketmaganini chatdan tekshiring."}
        await self.move_draft(draft["id"], "sending", self.results.get(draft["id"], unsure))
        self.results.pop(draft["id"], None)

    # Claude'dagi MCP so'rovlari

    async def handle(self, method: str, params: dict) -> dict:
        await asyncio.wait_for(self.ready.wait(), 30)
        return await Tools(self.gateway, self.titles, self.clock, self.deliver, STATE / "files", self.state.get("sent", {})).call(method, params)

    async def deliver(self, made: dict) -> dict | None:
        """Claude'da aytilgan xabar: avval botga yoziladi, keyin ketadi. None: ketgan-ketmagani noma'lum"""
        draft = {"id": f"m{uuid.uuid4().hex[:12]}", **made}
        name, done = f"draft:{draft['id']}", []

        async def work() -> None:
            await self.push({"newDraft": draft})
            done.append(await self.send(draft))
            if done[0] and done[0].get("message"):
                place = Target(draft["target"]["id"], draft["target"]["topic"], "").ref
                self.state.set("sent", {**self.state.get("sent", {}), place: done[0]["message"]})

        self.start(name, work())  # `busy` da turadi: aylanish uni ikkinchi marta boshlamaydi
        await asyncio.wait({self.busy[name]}, timeout=280 if made["target"].get("files") else 45)
        return done[0] if done else self.results.get(draft["id"])
