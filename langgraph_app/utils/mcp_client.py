import os
import asyncio
from typing import Optional, List, Any

from dotenv import load_dotenv

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools


load_dotenv()


class MCPClientFactory:
    """Factory that loads LangChain tools from this repo's MCP server via stdio."""

    def __init__(self, repo_root: Optional[str] = None, server_script: str = "server.py") -> None:
        self.repo_root = repo_root or os.getcwd()
        self.server_script = server_script

    def _stdio_params(self) -> StdioServerParameters:
        command = "uv" if os.getenv("USE_UV", "1") == "1" else os.getenv("PYTHON", "python")
        if command == "uv":
            return StdioServerParameters(
                command="uv",
                args=["--directory", self.repo_root, "run", self.server_script],
            )
        return StdioServerParameters(command=command, args=[self.server_script])

    async def _aload_tools(self) -> List[Any]:
        params = self._stdio_params()
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                return tools

    def load_tools(self) -> List[Any]:
        """Synchronously load tools from the MCP server using the adapters."""
        return asyncio.run(self._aload_tools())


