"""Bot endpointlari. Agent ularni Mini App kabi chaqiradi: Telegram imzolagan `initData` bilan."""
import base64
import time
from collections.abc import Awaitable, Callable

import httpx

FRESH = 45 * 60


class ApiError(Exception):
    def __init__(self, kind: str, status: int, text: str):
        super().__init__(f"{kind} ({status}): {text}")
        self.kind, self.status, self.text = kind, status, text


class ApiClient:
    def __init__(self, app_url: str, init_data: Callable[[], Awaitable[str]], http: httpx.AsyncClient | None = None):
        self.url = app_url
        self.init_data = init_data
        self.http = http or httpx.AsyncClient(timeout=20)
        self.header: str | None = None
        self.taken = 0.0

    async def refresh(self) -> None:
        data = await self.init_data()
        self.header = "TMA " + base64.b64encode(data.encode()).decode()
        self.taken = time.monotonic()

    async def call(self, name: str, payload: dict | None = None) -> dict:
        fresh = False
        if self.header is None or time.monotonic() - self.taken > FRESH:
            await self.refresh()
            fresh = True
        status, body = await self.post(name, payload or {})
        if status == 401 and not fresh:
            await self.refresh()
            status, body = await self.post(name, payload or {})
        if body.get("ok"):
            return body.get("result") or {}
        raise ApiError(body.get("error_type") or "HTTP", status, body.get("description") or "")

    async def post(self, name: str, payload: dict) -> tuple[int, dict]:
        try:
            res = await self.http.post(f"{self.url}/api/{name}", json=payload, headers={"Authorization": self.header})
        except httpx.HTTPError as error:
            raise ApiError("NETWORK", 0, type(error).__name__) from error
        try:
            body = res.json()
        except ValueError:
            body = {}
        return res.status_code, body if isinstance(body, dict) else {}
