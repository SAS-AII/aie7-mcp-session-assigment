from typing import Any, Dict

from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from langgraph_app.utils.mcp_client import MCPClientFactory


class ChessAgentGraph:
    """A ReAct agent that autonomously selects MCP tools based on user input.

    This replaces the previous explicit two-node graph (agent -> tool) so users can
    type natural language and let the agent choose and invoke tools automatically.
    """

    def __init__(self, model_name: str = "gpt-4o-mini", temperature: float = 0.0) -> None:
        # Load MCP tools from the local stdio server
        tools = MCPClientFactory().load_tools()

        # Create an LLM-backed ReAct agent wired with the MCP tools
        self.agent = create_react_agent(
            ChatOpenAI(model=model_name, temperature=temperature),
            tools,
            # Nudge the agent to avoid runaway loops on tool errors
            state_modifier=(
                "You are a helpful chess assistant. "
                "Use at most one or two tools to answer a question. "
                "If a tool returns an error (message starting with 'Error:'), "
                "explain the issue and stop instead of retrying repeatedly."
            ),
        )

    def run(self, user_input: str) -> Dict[str, Any]:
        """Invoke the agent with a free-form user message.

        Returns a dict containing the agent's final message under 'agent_response'.
        """
        # The prebuilt agent returns a dict with a 'messages' list (LangChain messages)
        result = self.agent.invoke({"messages": user_input}, config={"recursion_limit": 6})
        messages = result.get("messages", [])
        content = getattr(messages[-1], "content", messages[-1]) if messages else result
        return {"agent_response": content}


