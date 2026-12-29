"""Ichki buyruqlar: `start` (Claude ochilganda, hook), `run` (agentning o'zi), `mcp` (Claude ulanadi), `login` (egasi bir marta)."""
import asyncio
import logging
import os
import signal
import sys

from .config import STATE, ConfigError


async def _run() -> int:
    from .api import ApiClient
    from .config import PROJECTS, load, read_projects
    from .gateway import DEAD, Gateway, SignedOut, make_client
    from .loop import Agent
    from .state import State

    config = load()
    client = make_client(str(STATE / "tong"), config.api_id, config.api_hash)
    gateway = Gateway(client, config.bot)
    agent = Agent(config, gateway, ApiClient(config.app_url, gateway.init_data), State(STATE / "state.json"),
                  projects=lambda: read_projects(PROJECTS))
    # To'xtatilganda ham soket va Telegram tartibli yopiladi
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)
    try:
        await agent.run()
    except asyncio.CancelledError:
        return 0
    except (SignedOut, *DEAD):
        logging.error("Telegram sessiyasi yopilgan. Bir marta kiring: cd agent && uv run tong login")
        return 78
    return 0


async def _login() -> int:
    from .config import load
    from .gateway import make_client

    config = load()
    client = make_client(str(STATE / "tong"), config.api_id, config.api_hash)
    await client.start()
    print("Kirildi:", (await client.get_me()).first_name)
    await client.disconnect()
    return 0


def main() -> None:
    os.umask(0o077)
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command == "mcp":
        from .mcp_server import main as serve
        serve()
        return
    if command == "start":
        from .life import ensure_running
        ensure_running(wait=0)
        return
    if command not in ("run", "login"):
        sys.exit(__doc__)
    from .life import hold_lock
    lock = hold_lock()
    if lock is None:
        sys.exit("Agent allaqachon ishlayapti.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    for noisy in ("httpx", "httpcore", "telethon"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        sys.exit(asyncio.run(_run() if command == "run" else _login()))
    except (ConfigError, KeyboardInterrupt) as error:
        sys.exit(str(error) or "To'xtatildi.")


if __name__ == "__main__":
    main()
