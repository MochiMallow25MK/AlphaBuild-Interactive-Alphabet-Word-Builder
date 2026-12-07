# The hub sends live messages (markers, gestures, mood...) to every open web page.
# Python threads call hub.broadcast(); the hub passes the message to the web server loop.

import asyncio
import json


class Hub:
    def __init__(self):
        self.clients = set()
        self.loop = None

    def broadcast(self, message):
        """Can be called from any thread."""
        if self.loop is None or not self.clients:
            return
        text = json.dumps(message)
        asyncio.run_coroutine_threadsafe(self._send_all(text), self.loop)

    async def _send_all(self, text):
        for ws in list(self.clients):
            try:
                await ws.send_text(text)
            except Exception:
                self.clients.discard(ws)


hub = Hub()
