"""Sozlamalar: `.env` (kalitlar) va `projects.toml` (daily report commitlari olinadigan loyihalar). Ikkalasini ham egasi to'ldiradi."""
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
STATE = Path.home() / ".local/state/tong"
SOCKET = Path(os.environ.get("XDG_RUNTIME_DIR") or STATE) / "tong.sock"
PROMPTS = ROOT / "prompts"
PROJECTS = ROOT / "projects.toml"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Project:
    name: str
    path: Path


@dataclass(frozen=True)
class Config:
    api_id: int
    api_hash: str = field(repr=False)
    bot: str
    app_url: str
    claude_token: str | None = field(default=None, repr=False)
    projects: tuple[Project, ...] = ()


def read_projects(path: Path) -> tuple[Project, ...]:
    if not path.exists():
        return ()
    rows = tomllib.loads(path.read_text()).get("project", [])
    return tuple(Project(row["name"], Path(row["path"]).expanduser()) for row in rows)


def load(root: Path = ROOT) -> Config:
    env = dotenv_values(root / ".env")
    need = ["TONG_TG_API_ID", "TONG_TG_API_HASH", "TONG_BOT_USERNAME", "TONG_APP_URL"]
    missing = [name for name in need if not env.get(name)]
    if missing:
        raise ConfigError(".env da to'ldirilmagan: " + ", ".join(missing))
    return Config(
        api_id=int(env["TONG_TG_API_ID"]),
        api_hash=env["TONG_TG_API_HASH"],
        bot=env["TONG_BOT_USERNAME"].lstrip("@"),
        app_url=env["TONG_APP_URL"].rstrip("/"),
        claude_token=env.get("CLAUDE_CODE_OAUTH_TOKEN") or None,
        projects=read_projects(root / "projects.toml"),
    )
