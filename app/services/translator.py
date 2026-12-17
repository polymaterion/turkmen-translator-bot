import asyncio
import logging

import httpx

log = logging.getLogger(__name__)

BALANCE_HINTS = ("balance", "insufficient", "credit", "баланс", "недостаточно", "balans", "mablag")


class TranslationError(Exception):
    """kind: auth | balance | rate | client | server | network | bad_response"""

    def __init__(self, kind: str, message: str = "", status: int | None = None):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message
        self.status = status


def classify_error(status: int, message: str) -> str:
    if status in (401, 403):
        return "auth"
    if status == 402:
        return "balance"
    if status == 429:
        return "rate"
    if any(h in message.lower() for h in BALANCE_HINTS):
        return "balance"
    return "client"


class Translator:
    def __init__(self, api_key: str, url: str, model: str, timeout: float = 15.0,
                 retry_delay: float = 0.5, client: httpx.AsyncClient | None = None):
        self.api_key = api_key
        self.url = url
        self.model = model
        self.retry_delay = retry_delay
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def close(self) -> None:
        await self._client.aclose()

    async def _post(self, payload: dict) -> httpx.Response:
        return await self._client.post(
            self.url,
            json=payload,
            headers={"Content-Type": "application/json", "Authorization": self.api_key},
        )

    async def translate(self, text: str, source: str, target: str) -> str:
        payload = {"text": text, "source_lang": source, "target_lang": target, "model": self.model}

        resp: httpx.Response | None = None
        for attempt in (1, 2):  # один повтор при сетевых сбоях и 5xx
            try:
                resp = await self._post(payload)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt == 2:
                    raise TranslationError("network", type(exc).__name__) from exc
            else:
                if resp.status_code < 500:
                    break
                if attempt == 2:
                    raise TranslationError("server", f"HTTP {resp.status_code}", resp.status_code)
            await asyncio.sleep(self.retry_delay)

        assert resp is not None
        body = self._json(resp)
        if resp.status_code >= 400:
            message = str(body.get("message", "")) if isinstance(body, dict) else ""
            raise TranslationError(classify_error(resp.status_code, message), message, resp.status_code)

        translated = body.get("translated_text") if isinstance(body, dict) else None
        if not isinstance(translated, str) or not translated:
            raise TranslationError("bad_response", "no translated_text", resp.status_code)
        return translated

    @staticmethod
    def _json(resp: httpx.Response):
        try:
            return resp.json()
        except ValueError:
            return {}
