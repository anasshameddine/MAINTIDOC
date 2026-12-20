import asyncio
import concurrent.futures
import json
import os
import sys
import threading
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client


class MCPToolError(Exception):
    """L'outil a repondu par une erreur (refus, entree invalide...)."""


class MCPToolClient:
    """Client MCP synchrone : une connexion stdio persistante, geree dans un fil a part."""

    def __init__(self, timeout: float = 30.0):
        self._timeout = timeout
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._ready: concurrent.futures.Future = concurrent.futures.Future()
        self._stop: asyncio.Event | None = None
        self._runner = asyncio.run_coroutine_threadsafe(self._serve(), self._loop)
        self._session: ClientSession = self._ready.result(timeout=timeout)

    async def _serve(self) -> None:
        self._stop = asyncio.Event()
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "maintidoc_anass.mcp_server.server"],
            cwd=str(Path.cwd()),
            env=dict(os.environ),  # transmet MAINTIDOC_DB, MAINTIDOC_APPROVAL_SECRET...
        )
        try:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    self._ready.set_result(session)
                    await self._stop.wait()
        except BaseException as error:
            if not self._ready.done():
                self._ready.set_exception(error)
            raise

    def call(self, tool: str, arguments: dict) -> dict:
        future = asyncio.run_coroutine_threadsafe(
            self._session.call_tool(tool, arguments), self._loop
        )
        result = future.result(timeout=self._timeout)
        text = result.content[0].text if result.content else ""
        if result.is_error:
            raise MCPToolError(text.removeprefix(f"Error executing tool {tool}: "))
        return json.loads(text)

    def close(self) -> None:
        if self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
        try:
            self._runner.result(timeout=10)
        except Exception:
            pass
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)