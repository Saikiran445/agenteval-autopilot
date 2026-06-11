"""Phoenix MCP integration.

Connects to the Arize Phoenix MCP server (launched via npx @arizeai/phoenix-mcp)
to discover capabilities and query traces, prompts, datasets, and experiments.

Falls back gracefully to local synthetic data when MCP is unavailable.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class PhoenixCapabilities:
    available_tools: List[str] = field(default_factory=list)

    def supports(self, capability: str) -> bool:
        return capability in self.available_tools


class PhoenixMcpClient:
    def __init__(self, phoenix_base_url: str = "", phoenix_api_key: str = "") -> None:
        self.capabilities = PhoenixCapabilities()
        self._phoenix_base_url = phoenix_base_url
        self._phoenix_api_key = phoenix_api_key
        self._mcp_session = None
        self._connected = False

    def discover_capabilities(self) -> PhoenixCapabilities:
        """Discover available tools from the Phoenix MCP server."""
        if not self._phoenix_base_url:
            logger.info("Phoenix MCP: no base URL configured, using local synthetic capabilities.")
            self.capabilities = PhoenixCapabilities(
                available_tools=[
                    "local.synthetic_traces",
                    "local.synthetic_prompts",
                    "local.synthetic_experiments",
                ]
            )
            return self.capabilities

        try:
            tools = self._discover_mcp_tools_sync()
            self.capabilities = PhoenixCapabilities(available_tools=tools)
            self._connected = True
            logger.info("Phoenix MCP: discovered %d tools.", len(tools))
        except Exception as e:
            logger.warning("Phoenix MCP discovery failed: %s. Using local fallback.", e)
            self.capabilities = PhoenixCapabilities(
                available_tools=[
                    "local.synthetic_traces",
                    "local.synthetic_prompts",
                    "local.synthetic_experiments",
                ]
            )
        return self.capabilities

    def _discover_mcp_tools_sync(self) -> List[str]:
        """Synchronous wrapper around async MCP tool discovery."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If we're already in an async context, use a thread
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    return pool.submit(lambda: asyncio.run(self._discover_mcp_tools())).result(timeout=15)
            else:
                return loop.run_until_complete(self._discover_mcp_tools())
        except RuntimeError:
            return asyncio.run(self._discover_mcp_tools())

    async def _discover_mcp_tools(self) -> List[str]:
        """Connect to Phoenix MCP server and list available tools."""
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client

            env = {}
            if self._phoenix_base_url:
                env["PHOENIX_BASE_URL"] = self._phoenix_base_url
            if self._phoenix_api_key:
                env["PHOENIX_API_KEY"] = self._phoenix_api_key

            server_params = StdioServerParameters(
                command="npx",
                args=["-y", "@arizeai/phoenix-mcp"],
                env=env,
            )

            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools_result = await session.list_tools()
                    return [tool.name for tool in tools_result.tools]

        except ImportError:
            logger.warning("MCP SDK not installed.")
            return []
        except FileNotFoundError:
            logger.warning("npx not found. Install Node.js to use Phoenix MCP.")
            return []
        except Exception as e:
            logger.warning("MCP connection failed: %s", e)
            return []

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any] = None) -> Optional[Any]:
        """Call a tool on the Phoenix MCP server."""
        if not self._phoenix_base_url:
            return None

        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client

            env = {}
            if self._phoenix_base_url:
                env["PHOENIX_BASE_URL"] = self._phoenix_base_url
            if self._phoenix_api_key:
                env["PHOENIX_API_KEY"] = self._phoenix_api_key

            server_params = StdioServerParameters(
                command="npx",
                args=["-y", "@arizeai/phoenix-mcp"],
                env=env,
            )

            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments or {})
                    return result

        except Exception as e:
            logger.error("MCP tool call failed (%s): %s", tool_name, e)
            return None

    def capability_report(self) -> Dict[str, Any]:
        return {
            "available_tools": list(self.capabilities.available_tools),
            "connected": self._connected,
            "phoenix_url": self._phoenix_base_url or "not configured",
        }
