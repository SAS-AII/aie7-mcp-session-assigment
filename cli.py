import os
import asyncio
from typing import List

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

# MCP stdio client/session
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Adapters: load tools from an MCP session
from langchain_mcp_adapters.tools import load_mcp_tools


def _build_stdio_params() -> StdioServerParameters:
    repo_root = os.getcwd()
    use_uv = os.getenv("USE_UV", "1") == "1"
    if use_uv:
        return StdioServerParameters(
            command="uv",
            args=["--directory", repo_root, "run", "server.py"],
        )
    # Fallback to python
    py = os.getenv("PYTHON", "python")
    return StdioServerParameters(command=py, args=["server.py"])


async def run_cli() -> None:
    load_dotenv()

    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model_name, temperature=0)

    server_params = _build_stdio_params()

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools: List = await load_mcp_tools(session)

            agent = create_react_agent(llm, tools)

            print("MCP ReAct agent ready. Type 'exit' to quit.\n")
            while True:
                try:
                    user = input("You: ").strip()
                except (EOFError, KeyboardInterrupt):
                    print()
                    break
                if not user:
                    continue
                if user.lower() in {"exit", "quit", ":q"}:
                    break

                result = await agent.ainvoke({"messages": user})
                # Agent returns a dict with messages; the last is usually the AIMessage
                messages = result.get("messages", [])
                if messages:
                    print("Agent:", getattr(messages[-1], "content", messages[-1]))
                else:
                    # Fallback for minimal executors
                    print("Agent:", result)


if __name__ == "__main__":
    asyncio.run(run_cli())



