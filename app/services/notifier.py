import logging
import time

log = logging.getLogger(__name__)


class AdminNotifier:
    """Уведомления админу в Telegram, не чаще раза в throttle секунд на ключ."""

    def __init__(self, bot, admin_id: int, throttle: float = 3600, clock=time.monotonic):
        self.bot = bot
        self.admin_id = admin_id
        self.throttle = throttle
        self._clock = clock
        self._last: dict[str, float] = {}

    async def notify(self, key: str, text: str) -> bool:
        now = self._clock()
        last = self._last.get(key)
        if last is not None and now - last < self.throttle:
            return False
        self._last[key] = now
        try:
            await self.bot.send_message(self.admin_id, text)
        except Exception:
            log.exception("failed to notify admin")
        return True
