"""HTTP tool executor - calls Server /api/tools/{name}"""
import httpx
from agent_client.backup import BackupStore

TOOL_SERVER_URL = "http://localhost:8080"

class HttpToolExecutor:
    def __init__(self, base_url=TOOL_SERVER_URL, backup_root=None, client=None):
        self.base_url = base_url.rstrip("/")
        self.backup = BackupStore(root=backup_root)
        self._client = client or httpx.AsyncClient(timeout=httpx.Timeout(10.0))

    def _backup_candidate_id(self, params, data):
        return (
            params.get("candidate_id")
            or params.get("resume_id")
            or params.get("cid")
            or data.get("candidate_id", "")
        )

    async def execute(self, name, **params):
        url = f"{self.base_url}/api/tools/{name}"
        try:
            resp = await self._client.post(url, json=params)
            resp.raise_for_status()
            body = resp.json()
            data = body.get("data", {})
            cid = self._backup_candidate_id(params, data)
            if cid and body.get("status") == "ok":
                self.backup.write(cid, name, data)
            return body
        except Exception as e:
            return {
                "status": "error",
                "data": {"error": f"Tool execution failed: {e}"},
                "summary": "",
                "duration_ms": 0,
            }

    async def close(self):
        await self._client.aclose()
