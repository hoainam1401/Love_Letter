"""Serve the browser client and bridge WebSockets to the game server."""

import argparse
import asyncio
import json
import os
from pathlib import Path
import threading

from aiohttp import WSMsgType, web

from server import Server

ROOT = Path(__file__).resolve().parent
WEB_ROOT = ROOT / "web"


async def _closeWriter(writer):
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass


async def queryGameServer(app, payload, timeout=2.0):
    """Send one request to the TCP game server and return its JSON response."""
    reader, writer = await asyncio.wait_for(
        asyncio.open_connection(app["tcp_host"], app["tcp_port"]),
        timeout=timeout,
    )
    try:
        writer.write((json.dumps(payload) + "\n").encode("utf-8"))
        await writer.drain()
        line = await asyncio.wait_for(reader.readline(), timeout=timeout)
        if not line:
            raise ConnectionError("The game server closed the connection")
        return json.loads(line.decode("utf-8"))
    finally:
        await _closeWriter(writer)


async def websocket_bridge(request):
    """Bridge one browser WebSocket to one TCP connection on the game server."""
    websocket = web.WebSocketResponse(max_msg_size=4096, heartbeat=30)
    await websocket.prepare(request)

    try:
        reader, writer = await asyncio.open_connection(
            request.app["tcp_host"], request.app["tcp_port"]
        )
    except OSError:
        await websocket.send_json(
            {"type": "error", "message": "The game server is unavailable"}
        )
        await websocket.close()
        return websocket

    async def browser_to_game():
        async for message in websocket:
            if message.type == WSMsgType.TEXT:
                writer.write(message.data.encode("utf-8") + b"\n")
                await writer.drain()
            elif message.type == WSMsgType.ERROR:
                break

    async def game_to_browser():
        while line := await reader.readline():
            await websocket.send_str(line.decode("utf-8").rstrip("\n"))

    tasks = {
        asyncio.create_task(browser_to_game()),
        asyncio.create_task(game_to_browser()),
    }
    _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    await _closeWriter(writer)
    await websocket.close()
    return websocket


async def index(_request):
    return web.FileResponse(WEB_ROOT / "index.html")


async def manifest(_request):
    return web.FileResponse(
        WEB_ROOT / "manifest.webmanifest",
        headers={"Content-Type": "application/manifest+json"},
    )


async def service_worker(_request):
    return web.FileResponse(
        WEB_ROOT / "sw.js",
        headers={
            "Content-Type": "text/javascript",
            "Service-Worker-Allowed": "/",
            "Cache-Control": "no-cache",
        },
    )


async def health(request):
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(request.app["tcp_host"], request.app["tcp_port"]),
            timeout=1.0,
        )
        await _closeWriter(writer)
        return web.json_response({"status": "ok"})
    except (OSError, asyncio.TimeoutError):
        return web.json_response(
            {"status": "unavailable", "error": "The game server is unavailable"},
            status=503,
        )


async def public_rooms(request):
    try:
        result = await queryGameServer(request.app, {"type": "list_rooms"})
        return web.json_response({"rooms": result.get("rooms", [])})
    except (OSError, asyncio.TimeoutError, ValueError, ConnectionError):
        return web.json_response(
            {"rooms": [], "error": "The game server is unavailable"},
            status=503,
        )


async def stop_game_server(app):
    server = app.get("gameServer")
    if server is not None:
        server.stop()


def create_app(tcp_host="127.0.0.1", tcp_port=21011, game_server=None):
    """Build the aiohttp app serving static files, APIs, and WebSockets."""
    app = web.Application(client_max_size=4096)
    app["tcp_host"] = tcp_host
    app["tcp_port"] = tcp_port
    app["gameServer"] = game_server
    app.router.add_get("/", index)
    app.router.add_get("/ws", websocket_bridge)
    app.router.add_get("/health", health)
    app.router.add_get("/api/rooms", public_rooms)
    app.router.add_get("/manifest.webmanifest", manifest)
    app.router.add_get("/sw.js", service_worker)
    app.router.add_static("/static", WEB_ROOT, show_index=False)
    app.router.add_static("/images", ROOT / "images", show_index=False)
    app.on_shutdown.append(stop_game_server)
    return app


def main():
    """Parse CLI flags, optionally start the embedded game server, serve HTTP."""
    parser = argparse.ArgumentParser(description="Love Letter browser game server")
    parser.add_argument("--host", default="0.0.0.0", help="Website bind address")
    parser.add_argument(
        "--port",
        default=int(os.getenv("PORT", "8000")),
        type=int,
        help="Website port (defaults to $PORT or 8000)",
    )
    parser.add_argument(
        "--tcp-port", default=21011, type=int, help="Internal game port"
    )
    parser.add_argument(
        "--external-game-server",
        action="store_true",
        help="Do not start server.py; proxy to an already running local game server",
    )
    args = parser.parse_args()

    game_server = None
    if not args.external_game_server:
        game_server = Server(
            host="127.0.0.1",
            port=args.tcp_port,
            start=False,
        )
        thread = threading.Thread(
            target=game_server.serve_forever,
            daemon=True,
        )
        thread.start()

    print(f"Website is available at http://localhost:{args.port}")
    web.run_app(
        create_app(
            tcp_port=args.tcp_port,
            game_server=game_server,
        ),
        host=args.host,
        port=args.port,
        print=None,
    )


if __name__ == "__main__":
    main()
