from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_MATCH_REQUEST_BYTES = 4096


class MatchBodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] not in ("/api/v1/job-matches", "/api/v1/job-matches/")
        ):
            await self.app(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                # Nothing reaches the client; answering records a client abort, not a server error.
                await Response(status_code=499)(scope, receive, send)
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_MATCH_REQUEST_BYTES:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request too large"},
                    headers={"Cache-Control": "no-store"},
                )
                await response(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        delivered = False

        async def buffered_receive() -> Message:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, buffered_receive, send)
