"""Agent holati: har chatda oxirgi ko'rilgan xabar. Fayl atomik yoziladi, faqat egasiga ochiq."""
import json
import os
from pathlib import Path


class State:
    def __init__(self, path: Path):
        self.path = path
        try:
            self.data = json.loads(path.read_text())
        except (FileNotFoundError, ValueError):
            self.data = {}
        self.data.setdefault("cursors", {})

    def cursor(self, ref: str) -> int | None:
        return self.data["cursors"].get(ref)

    def move(self, ref: str, message_id: int) -> None:
        self.data["cursors"][ref] = max(message_id, self.cursor(ref) or 0)
        self.save()

    def keep_only(self, refs: set[str]) -> None:
        """O'chirilgan chat qayta yoqilsa, yana oxirgi bir kundan boshlanadi"""
        kept = {ref: value for ref, value in self.data["cursors"].items() if ref in refs}
        if kept != self.data["cursors"]:
            self.data["cursors"] = kept
            self.save()

    def get(self, name: str, default=None):
        return self.data.get(name, default)

    def set(self, name: str, value) -> None:
        self.data[name] = value
        self.save()

    def save(self) -> None:
        temp = self.path.with_suffix(".tmp")
        with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
            json.dump(self.data, file)
        temp.replace(self.path)
