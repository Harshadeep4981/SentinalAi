"""Per-browser ownership for the public synthetic demo's monitoring sessions."""
import secrets
import threading
from urllib.parse import unquote

from starlette.responses import JSONResponse


class SessionOwnerRegistry:
    """Single-process ownership registry; the public demo uses one worker."""
    def __init__(self):
        self._lock = threading.Lock()
        self._owners: dict[str, str] = {}

    def bind(self, session_id: str, owner: str) -> None:
        with self._lock:
            self._owners[session_id] = owner

    def owns(self, session_id: str, owner: str) -> bool:
        with self._lock:
            return secrets.compare_digest(self._owners.get(session_id, ""), owner)

    def session_ids(self, owner: str) -> set[str]:
        with self._lock:
            return {session_id for session_id, value in self._owners.items()
                    if secrets.compare_digest(value, owner)}


class DemoSessionAccess:
    """Issue an HttpOnly browser owner cookie and hide sessions owned by other browsers."""
    COOKIE = "sentinel_demo_owner"

    def __init__(self, app, registry: SessionOwnerRegistry, enabled: bool):
        self.app = app
        self.registry = registry
        self.enabled = enabled

    @classmethod
    def _cookie(cls, scope) -> str | None:
        raw = next((value for name, value in scope.get("headers", []) if name.lower() == b"cookie"), b"")
        for part in raw.decode("latin-1", errors="ignore").split(";"):
            name, separator, value = part.strip().partition("=")
            if separator and name == cls.COOKIE:
                value = unquote(value)
                if 40 <= len(value) <= 64 and all(char.isalnum() or char in "_-" for char in value):
                    return value
        return None

    async def __call__(self, scope, receive, send):
        if not self.enabled or scope.get("type") != "http":
            return await self.app(scope, receive, send)

        # The deployed frontend and API share the origin. Local Vite rewrites
        # /api for development, so reproduce that rewrite at the ASGI boundary.
        if scope.get("path", "").startswith("/api/"):
            scope = dict(scope)
            scope["path"] = scope["path"][4:]

        owner = self._cookie(scope)
        issued = owner is None
        if issued:
            owner = secrets.token_urlsafe(32)
        scope.setdefault("state", {})["session_owner"] = owner

        parts = scope.get("path", "").strip("/").split("/")
        if len(parts) >= 2 and parts[0] == "sessions" and not self.registry.owns(parts[1], owner):
            response = JSONResponse(status_code=404, content={"error": {
                "code": "unknown_session", "message": "Unknown monitoring session"}})
            return await self._send(response, scope, receive, send, owner if issued else None)

        async def send_with_cookie(message):
            if issued and message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"set-cookie", self._set_cookie(owner)))
                headers.append((b"cache-control", b"no-store"))
                message["headers"] = headers
            await send(message)

        return await self.app(scope, receive, send_with_cookie)

    @classmethod
    async def _send(cls, response, scope, receive, send, owner):
        if owner is None:
            return await response(scope, receive, send)

        async def send_with_cookie(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"set-cookie", cls._set_cookie(owner)))
                headers.append((b"cache-control", b"no-store"))
                message["headers"] = headers
            await send(message)

        return await response(scope, receive, send_with_cookie)

    @classmethod
    def _set_cookie(cls, owner: str) -> bytes:
        return f"{cls.COOKIE}={owner}; Path=/; Max-Age=86400; HttpOnly; Secure; SameSite=Strict".encode("ascii")
