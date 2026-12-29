"""Egasi aytgan xabarning qoralamasi: qabul qiluvchini kod topadi."""
from .names import Target, exact, find


def addressed(to: str | None, text: str, send_at: int | None, targets: list[Target], pictures: bool = False) -> dict:
    """Bitta aniq mos kelsa darhol ketadi (`approved`). Qisman yoki bir nechta bo'lsa egasi tanlaydi, topilmasa xato."""
    base = {"text": text, "sendAt": send_at, "target": None, "targetTitle": None, "choices": None, "error": None}
    if not text.strip() and not pictures:
        return {**base, "status": "failed", "error": "Xabar matni tushunarsiz. Qayta aytib ko'ring."}
    if not to:
        return {**base, "status": "failed", "error": "Kimga yozish aytilmagan."}
    found = find(to, targets)
    if not found:
        return {**base, "status": "failed", "error": f"\"{to[:60]}\" topilmadi. Telegram'dagi nomini ayting."}
    if len(found) == 1 and exact(to, targets):
        return {**base, "status": "approved", "target": found[0].as_dict(), "targetTitle": found[0].title}
    return {**base, "status": "choose", "targetTitle": to[:60], "choices": [target.as_dict() for target in found]}
