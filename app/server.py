"""Local Streamlit launcher with explicit WebSocket disconnect handling."""

import asyncio
import atexit
import sys
from pathlib import Path

from starlette.middleware import Middleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocketDisconnect


class WebSocketLifecycleMiddleware:
    """Reject queued sends after disconnect instead of sending on a closed socket."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "websocket":
            await self.app(scope, receive, send)
            return

        closed = False
        close_code = 1000
        send_lock = asyncio.Lock()

        async def receive_message() -> Message:
            nonlocal closed, close_code
            message = await receive()
            if message["type"] == "websocket.disconnect":
                closed = True
                close_code = message.get("code", 1000)
            return message

        async def send_message(message: Message) -> None:
            nonlocal closed, close_code
            async with send_lock:
                if closed and message["type"] == "websocket.send":
                    raise WebSocketDisconnect(close_code)
                if message["type"] == "websocket.close":
                    closed = True
                    close_code = message.get("code", 1000)
                await send(message)

        await self.app(scope, receive_message, send_message)


class RegistryMaintenanceMiddleware:
    """Start and close the process-owned question registry maintenance path."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "lifespan":
            await self.app(scope, receive, send)
            return
        from app.question_jobs import get_question_job_registry

        registry = get_question_job_registry()
        registry.start_maintenance()
        try:
            await self.app(scope, receive, send)
        finally:
            registry.close_maintenance()


def create_event_loop() -> asyncio.AbstractEventLoop:
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop()
    return asyncio.new_event_loop()


def main() -> None:
    import streamlit as st
    import uvicorn
    from streamlit import config

    from app.question_jobs import get_question_job_registry

    registry = get_question_job_registry()
    atexit.register(registry.close_maintenance)

    config.set_option("server.address", "127.0.0.1")
    application = st.App(
        Path(__file__).with_name("ui.py"),
        middleware=[
            Middleware(RegistryMaintenanceMiddleware),
            Middleware(WebSocketLifecycleMiddleware),
        ],
    )
    ping_interval = config.get_option("server.websocketPingInterval")
    if ping_interval is None:
        ping_interval = 30
    uvicorn.run(
        application,
        host="127.0.0.1",
        port=config.get_option("server.port"),
        loop="app.server:create_event_loop",
        ws="websockets-sansio",
        ws_max_size=config.get_option("server.maxMessageSize") * 1024 * 1024,
        ws_per_message_deflate=config.get_option("server.enableWebsocketCompression"),
        ws_ping_interval=ping_interval,
        ws_ping_timeout=ping_interval,
        ssl_certfile=config.get_option("server.sslCertFile"),
        ssl_keyfile=config.get_option("server.sslKeyFile"),
        # Preserve Streamlit's non-propagating console handlers.
        log_config=None,
        log_level="info",
        access_log=False,
    )


if __name__ == "__main__":
    main()
