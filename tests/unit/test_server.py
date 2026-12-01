import asyncio
import logging
import socket

import pytest
import streamlit as st
import uvicorn
from starlette.types import Message, Receive, Scope, Send
from starlette.websockets import WebSocketDisconnect
from streamlit import config

from app.server import WebSocketLifecycleMiddleware, main

pytestmark = pytest.mark.allow_loopback


@pytest.mark.parametrize("port_in_use", [False, True])
def test_launcher_reports_bound_url_or_startup_failure(
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    port_in_use: bool,
    allowed_loopback_endpoints: set[tuple[str, int]],
) -> None:
    logger = logging.getLogger("uvicorn.error")
    monkeypatch.setattr(logger, "handlers", [logging.StreamHandler()])
    monkeypatch.setattr(logger, "propagate", False)
    monkeypatch.setattr(logger, "level", logging.INFO)
    response: list[bytes] = []
    bound_ports: list[int] = []

    async def application(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await receive()
            await send({"type": "lifespan.startup.complete"})
            await receive()
            await send({"type": "lifespan.shutdown.complete"})
            return
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-length", b"2")],
            }
        )
        await send({"type": "http.response.body", "body": b"ok"})

    async def check_listener_and_stop(server: uvicorn.Server) -> None:
        sockets = server.servers[0].sockets
        assert sockets is not None
        port = sockets[0].getsockname()[1]
        bound_ports.append(port)
        allowed_loopback_endpoints.add(("127.0.0.1", port))
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        try:
            writer.write(
                b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
            )
            await writer.drain()
            response.append(await asyncio.wait_for(reader.read(), timeout=5))
        finally:
            writer.close()
            await writer.wait_closed()
        server.should_exit = True

    monkeypatch.setattr(st, "App", lambda *args, **kwargs: application)
    monkeypatch.setattr(uvicorn.Server, "main_loop", check_listener_and_stop)
    get_option = config.get_option
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        port = occupied.getsockname()[1] if port_in_use else 0
        monkeypatch.setattr(
            config,
            "get_option",
            lambda key: port if key == "server.port" else get_option(key),
        )
        if port_in_use:
            with pytest.raises(SystemExit) as failure:
                main()
            assert failure.value.code != 0
        else:
            main()

    output = capfd.readouterr().err
    if port_in_use:
        assert "Uvicorn running on" not in output
        assert output.strip()
        assert not bound_ports
    else:
        assert b"200 OK" in response[0]
        assert response[0].endswith(b"ok")
        assert f"Uvicorn running on http://127.0.0.1:{bound_ports[0]}" in output
        assert "Shutting down" in output
        assert "Finished server process" in output


@pytest.mark.parametrize("closure", ["server", "client"])
def test_websocket_queued_send_after_close_signals_disconnect(closure: str) -> None:
    sent: list[Message] = []

    async def application(scope: Scope, receive: Receive, send: Send) -> None:
        await send({"type": "websocket.accept"})
        if closure == "server":
            await send({"type": "websocket.close", "code": 1000})
        else:
            await receive()
        with pytest.raises(WebSocketDisconnect):
            await send({"type": "websocket.send", "bytes": b"queued"})

    async def receive() -> Message:
        return {"type": "websocket.disconnect", "code": 1001}

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(
        WebSocketLifecycleMiddleware(application)({"type": "websocket"}, receive, send)
    )
    assert all(message["type"] != "websocket.send" for message in sent)


def test_open_websocket_and_http_messages_pass_through() -> None:
    sent: list[Message] = []

    async def application(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.accept"})
            await send({"type": "websocket.send", "bytes": b"answer"})
        else:
            await send({"type": "http.response.start", "status": 200})
            await send({"type": "http.response.body", "body": b"ok"})

    async def receive() -> Message:
        return {"type": "http.request"}

    async def send(message: Message) -> None:
        sent.append(message)

    middleware = WebSocketLifecycleMiddleware(application)
    for connection_type in ("websocket", "http"):
        asyncio.run(middleware({"type": connection_type}, receive, send))

    assert [message["type"] for message in sent] == [
        "websocket.accept",
        "websocket.send",
        "http.response.start",
        "http.response.body",
    ]


def test_unrelated_send_errors_are_not_hidden() -> None:
    async def application(scope: Scope, receive: Receive, send: Send) -> None:
        await send({"type": "websocket.send", "bytes": b"answer"})

    async def receive() -> Message:
        return {"type": "websocket.connect"}

    async def send(message: Message) -> None:
        raise RuntimeError("unexpected server failure")

    with pytest.raises(RuntimeError, match="unexpected server failure"):
        asyncio.run(
            WebSocketLifecycleMiddleware(application)(
                {"type": "websocket"}, receive, send
            )
        )


def test_concurrent_close_and_queued_send_are_serialized() -> None:
    sent: list[str] = []

    async def exercise() -> None:
        closing = asyncio.Event()
        release_close = asyncio.Event()

        async def application(scope: Scope, receive: Receive, send: Send) -> None:
            close_task = asyncio.ensure_future(
                send({"type": "websocket.close", "code": 1000})
            )
            await closing.wait()
            queued_send = asyncio.ensure_future(
                send({"type": "websocket.send", "bytes": b"queued"})
            )
            await asyncio.sleep(0)
            release_close.set()
            await close_task
            with pytest.raises(WebSocketDisconnect):
                await queued_send

        async def receive() -> Message:
            return {"type": "websocket.connect"}

        async def send(message: Message) -> None:
            sent.append(message["type"])
            if message["type"] == "websocket.close":
                closing.set()
                await release_close.wait()

        await WebSocketLifecycleMiddleware(application)(
            {"type": "websocket"}, receive, send
        )

    asyncio.run(exercise())
    assert sent == ["websocket.close"]
