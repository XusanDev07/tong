"""Odam va guruh nomini topish: lotin va kirill, o' va oʻ, "Bekzod akaga" ham "Bekzod" ni topadi."""
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

_CYRILLIC = dict(zip("абвгдезийклмнопрстуфхцыэўқғҳ", "a b v g d e z i y k l m n o p r s t u f x s i e o q g h".split(), strict=True)) | {
    "ё": "yo", "ж": "j", "ч": "ch", "ш": "sh", "щ": "sh", "ю": "yu", "я": "ya", "ъ": "", "ь": "",
}
_NOISE = {"aka", "opa", "uka", "singil", "guruh", "guruhi", "guruhiga", "topik", "topigi", "topigiga", "chat", "chati", "ga"}
_OWN = {"me", "myself", "men", "ozim", "saved messages", "saqlangan habarlar", "izbrannoe"}  # plain() dan o'tgan ko'rinishi
_SUFFIX = re.compile(r"(?<=\w{3})(ga|ka|qa|ning|ni|dagi|dan|da)$")


@dataclass(frozen=True)
class Target:
    """id: Telegram peer ID (matn), topic: topik ID'si yoki None"""
    id: str
    topic: int | None
    title: str
    username: str | None = None
    last_at: int = 0
    own: bool = False  # Saqlangan xabarlar

    def as_dict(self) -> dict:
        return {"id": self.id, "topic": self.topic, "title": self.title}

    @property
    def ref(self) -> str:
        return f"{self.id}:{self.topic}" if self.topic else self.id


def plain(text: str) -> str:
    text = "".join(_CYRILLIC.get(ch, ch) for ch in text.lower())
    text = re.sub(r"['’‘ʻʼ`´]", "", text).replace("kh", "h").replace("x", "h")  # Khusan = Xusan = Husan
    return re.sub(r"[^\w]+", " ", text).strip()


def words(text: str) -> list[str]:
    found = plain(text).split()
    return [word for word in found if word not in _NOISE] or found


def _score(query: list[str], target: Target, fuzzy: bool) -> int:
    if target.username and plain(target.username) == "".join(query):
        return 4
    title = words(target.title)
    if query == title:
        return 4
    if all(word in title for word in query):
        return 3
    if len(max(query, key=len)) > 1 and all(any(part.startswith(word) for part in title) for word in query):
        return 2
    if not fuzzy:
        return 0
    close = all(any(SequenceMatcher(None, word, part).ratio() >= 0.84 for part in title) for word in query)
    return 1 if close else 0


def _variants(query: str) -> list[list[str]]:
    """So'zlar va qo'shimchasiz ko'rinishi"""
    asked = words(query.removeprefix("@"))
    bare = [_SUFFIX.sub("", word) for word in asked]
    return [asked] if bare == asked else [asked, bare]


def exact(query: str, targets: list[Target]) -> list[Target]:
    """Faqat to'liq mos kelganlari: o'zining chati, ref, username yoki butun nom. Xabar shu bilangina tasdiqsiz ketadi."""
    said = plain(query)
    if own := [target for target in targets if target.own and (said in _OWN or _SUFFIX.sub("", said) in _OWN)]:
        return own
    if same := [target for target in targets if target.ref == query.strip()]:
        return same
    for variant in filter(None, _variants(query)):
        if same := [target for target in targets if _score(variant, target, False) == 4]:
            return same
    return []


def find(query: str, targets: list[Target], limit: int = 6) -> list[Target]:
    """Eng yaxshi mos kelganlari, oxirgi yozishilgani oldinda. Bittadan ko'p bo'lsa, tanlashni egasi qiladi."""
    if same := exact(query, targets):
        return sorted(same, key=lambda target: -target.last_at)[:limit]
    variants = [variant for variant in _variants(query) if variant]
    for variant, fuzzy in [(variant, False) for variant in variants] + [(variant, True) for variant in variants]:
        scored = [(score, target) for target in targets if (score := _score(variant, target, fuzzy))]
        if scored:
            best = max(score for score, _ in scored)
            top = [target for score, target in scored if score == best]
            return sorted(top, key=lambda target: -target.last_at)[:limit]
    return []


def says_name(text: str, names: list[str]) -> bool:
    """Matnda egasining ismi alohida so'z bo'lib turibdimi ("Xusanga", "Хусан" ham)"""
    wanted = {word for name in names for word in plain(name).split() if len(word) > 2}
    return any(word in wanted or _SUFFIX.sub("", word) in wanted for word in plain(text).split())
