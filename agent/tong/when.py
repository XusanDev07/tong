"""Vaqt: hamma joyda Toshkent (UTC+5, yozgi vaqt yo'q)"""
import re
from datetime import UTC, datetime, timedelta, timezone

TASHKENT = timezone(timedelta(hours=5))


def local(unix: float) -> datetime:
    return datetime.fromtimestamp(unix, TASHKENT)


def stamp(unix: float) -> str:
    return local(unix).strftime("%Y-%m-%d %H:%M")


def parse_since(value: str, now: float) -> int:
    """'24h', '3d' yoki '2026-12-23' (o'sha kun boshidan)"""
    if found := re.fullmatch(r"(\d{1,4})\s*([hd])", value.strip()):
        return int(now) - int(found[1]) * (3600 if found[2] == "h" else 86400)
    try:
        return int(datetime.strptime(value.strip(), "%Y-%m-%d").replace(tzinfo=TASHKENT).timestamp())
    except ValueError:
        raise ValueError("since: 24h, 3d yoki 2026-12-23 ko'rinishida bo'lsin") from None


def parse_moment(value: str | None) -> int | None:
    """'2026-12-25 10:00' Toshkent vaqti bilan"""
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(value.strip())
    except ValueError:
        raise ValueError("send_at: 2026-12-25 10:00 ko'rinishida bo'lsin") from None
    return int((moment if moment.tzinfo else moment.replace(tzinfo=TASHKENT)).timestamp())


def workday_start(now: float) -> int:
    """Oldingi ish kunining boshi: dushanba kuni juma ham kiradi"""
    day = local(now).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    while day.weekday() > 4:
        day -= timedelta(days=1)
    return int(day.astimezone(UTC).timestamp())
