"""Asyncio TCP server that speaks the Galil telnet protocol.

The real controller listens on TCP port 23. Binding to 23 needs elevated
privileges, so the default here is 2300; pass ``--port 23`` (as root) to mimic
the hardware exactly.
"""

from __future__ import annotations

import asyncio
import logging

from . import protocol
from .controller import Controller

log = logging.getLogger("galil_emu.server")


class GalilServer:
    def __init__(self, controller: Controller | None = None) -> None:
        # One shared controller = one machine's register state, like the real
        # hardware where every client sees the same variables.
        self.controller = controller or Controller()

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        peer = writer.get_extra_info("peername")
        log.info("connect %s", peer)
        buffer = b""
        try:
            while True:
                chunk = await reader.read(4096)
                if not chunk:
                    break
                buffer += chunk
                commands, buffer = protocol.split_commands(buffer)
                for raw in commands:
                    reply = self.controller.execute(raw)
                    log.debug("%s  %r -> %r", peer, raw, reply)
                    writer.write(reply)
                await writer.drain()
        except (ConnectionResetError, asyncio.IncompleteReadError):
            pass
        finally:
            log.info("disconnect %s", peer)
            writer.close()

    async def serve(self, host: str = "0.0.0.0", port: int = 2300) -> None:
        server = await asyncio.start_server(self.handle_client, host, port)
        addrs = ", ".join(str(s.getsockname()) for s in server.sockets)
        log.info("Galil emulator listening on %s", addrs)
        async with server:
            await server.serve_forever()


async def run(host: str = "0.0.0.0", port: int = 2300) -> None:
    await GalilServer().serve(host, port)
