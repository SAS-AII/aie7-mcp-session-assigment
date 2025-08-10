import os
import asyncio
from dotenv import load_dotenv

from cli import run_cli


def main() -> None:
    load_dotenv()
    print("MCP ReAct agent (autonomous tool use). Type 'exit' to quit.\n")
    asyncio.run(run_cli())


if __name__ == "__main__":
    main()


