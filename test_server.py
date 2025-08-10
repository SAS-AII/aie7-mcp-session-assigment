from mcp.client.stdio import stdio_client

async def main():
    # Connect via stdio to a local script
    async with stdio_client("server.py") as client:
        tools = await client.list_tools()
        print(f"Available tools: {tools}")
        result = await client.call_tool("web_search", {"query": "What is the capital of France?"})
        print(f"Result: {result}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())