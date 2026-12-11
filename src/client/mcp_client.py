import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@asynccontextmanager
async def connect_to_server() -> AsyncIterator[ClientSession]:
    """Start the MCP server over stdio and close it when the caller finishes."""
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.server.mcp_server"],
        cwd=PROJECT_ROOT,
    )
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(
            reader, writer, read_timeout_seconds=timedelta(seconds=15)
        ) as session:
            await session.initialize()
            yield session