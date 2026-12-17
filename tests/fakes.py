import asyncio


class FakeTranslator:
    def __init__(self, result=None, error=None, delay=0.0):
        self.calls = []
        self.result = result
        self.error = error
        self.delay = delay

    async def translate(self, text, source, target):
        self.calls.append((text, source, target))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.result or f"[{source}>{target}] {text}"
