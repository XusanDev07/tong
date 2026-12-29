"""Agentning umri: Claude ochilganda o'zi ishga tushadi, Claude yopilsa o'zi to'xtaydi. Alohida xizmat yo'q."""
import fcntl
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from .config import ROOT, SOCKET, STATE

LOG = STATE / "agent.log"


def hold_lock(path: Path = STATE / "agent.lock"):
    """Telegram sessiyasini ikki jarayon ochmasin. Band bo'lsa None."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    file = open(path, "a")  # noqa: SIM115 - qulf jarayon tugaguncha ochiq turadi
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        return None
    return file


def is_running() -> bool:
    lock = hold_lock()
    if lock is None:
        return True
    lock.close()
    return False


def _answers() -> bool:
    with socket.socket(socket.AF_UNIX) as probe:
        return probe.connect_ex(str(SOCKET)) == 0


def ensure_running(wait: float = 25) -> bool:
    if not is_running():
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        if LOG.exists() and LOG.stat().st_size > 2_000_000:
            LOG.replace(LOG.with_suffix(".old.log"))
        with os.fdopen(os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a") as log:
            subprocess.Popen([sys.executable, "-m", "tong", "run"], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                             start_new_session=True)
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if _answers():
            return True
        time.sleep(0.2)
    return False


def claude_open(proc: Path = Path("/proc"), me: int | None = None) -> bool:
    """Claude Desktop yoki Claude Code ochiqmi. Agentning o'zi ishga tushirgan Claude hisoblanmaydi."""
    me = me or os.getpid()
    for path in proc.iterdir():
        if not path.name.isdigit():
            continue
        try:
            head, _, tail = (path / "stat").read_text().rpartition(")")
        except OSError:
            continue
        name = head.partition("(")[2]
        if name == "claude-desktop" or (name == "claude" and int(tail.split()[1]) != me):
            return True
    return False
