from typing import Any, Dict

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI


class AgentNode:
    """Simple LLM agent node that echoes guidance and can be extended to tool calling.

    For brevity, this node only performs a direct model call. Tool routing is handled
    by separate nodes to keep the graph easy to follow.
    """

    def __init__(self, model_name: str = "gpt-4o-mini", temperature: float = 0.0) -> None:
        self.model = ChatOpenAI(model=model_name, temperature=temperature)

    def process_input(self, state: Dict[str, Any]) -> Dict[str, Any]:
        user_input = str(state.get("input", "")).strip()
        if not user_input:
            return {"agent_response": "Please provide an input."}
        response = self.model.invoke([HumanMessage(content=user_input)])
        return {"agent_response": str(response.content)}


