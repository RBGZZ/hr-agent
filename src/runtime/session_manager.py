"""Per-candidate serialization (asyncio.Lock) over the file-backed store.
Same candidate => serialized; different candidates => parallel."""
import asyncio
from runtime.session_store import SessionStore


class SessionManager:
    def __init__(self, root=None):
        self._store = SessionStore(root) if root else SessionStore()
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock(self, cid: str) -> asyncio.Lock:
        return self._locks.setdefault(cid, asyncio.Lock())

    async def run(self, cid: str, event, handler):
        async with self._lock(cid):                 # whole turn held
            state = self._store.load_state(cid)
            new_state = await handler(state, event)
            if new_state is not None:
                self._store.save_state(new_state)
            return new_state
