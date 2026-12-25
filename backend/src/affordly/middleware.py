import logging
import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from affordly.errors import error_response

logger = logging.getLogger("affordly.requests")

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
MAX_BODY_BYTES = 5 * 1024 * 1024


class RequestGuardMiddleware:
    """Blocks cross-site writes and oversized bodies, adds headers, logs without personal data."""

    def __init__(self, app: ASGIApp, app_origin: str) -> None:
        self.app = app
        self.app_origin = app_origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status = 500
        received = 0

        async def counted_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                raise HTTPException(413)
            return message

        async def secured_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "no-store"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "same-origin"
                headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
            await send(message)

        if self._is_cross_site_write(scope):
            blocked = error_response(
                403, "cross_site_request", "This request came from another site, so we blocked it."
            )
            await blocked(scope, receive, secured_send)
        else:
            await self.app(scope, counted_receive, secured_send)

        # The query string is left out because it can contain search text.
        logger.info(
            "%s %s %s %dms",
            scope["method"],
            scope["path"],
            status,
            (time.perf_counter() - started) * 1000,
        )

    def _is_cross_site_write(self, scope: Scope) -> bool:
        if scope["method"] in SAFE_METHODS:
            return False
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        if origin is not None:
            return origin != self.app_origin
        return headers.get("sec-fetch-site", "same-origin") not in {"same-origin", "none"}
