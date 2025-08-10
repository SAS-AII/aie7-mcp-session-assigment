from typing import Any, Dict, Optional


class ChessToolWrapper:
    """Thin wrapper to give nicer method names around MCP chess tools.

    This class is intentionally simple; it expects a LangChain MCP toolkit (tool registry)
    and invokes tools by name, returning their string outputs.
    """

    def __init__(self, tool_registry: Dict[str, Any]):
        self.tools = tool_registry

    def player_stats(self) -> str:
        return self._invoke("chess_player_stats")

    def recent_matches(self, limit: int = 5) -> str:
        return self._invoke("chess_recent_matches", {"limit": int(limit)})

    def last_match(self) -> str:
        return self._invoke("chess_last_match")

    def analyze_recent_game(self, game_index: int = 0, movetime_ms: int = 500) -> str:
        return self._invoke(
            "chess_analyze_recent_game",
            {"game_index": int(game_index), "movetime_ms": int(movetime_ms)},
        )

    def analyze_pgn(self, pgn_string: str, movetime_ms: int = 500) -> str:
        return self._invoke(
            "chess_analyze_pgn",
            {"pgn_string": str(pgn_string), "movetime_ms": int(movetime_ms)},
        )

    def analyze_game_id(self, game_id: str, movetime_ms: int = 500) -> str:
        return self._invoke(
            "chess_analyze_game_id",
            {"game_id": str(game_id), "movetime_ms": int(movetime_ms)},
        )

    def analyze_multiple_pgn(self, pgn_strings: str, movetime_ms: int = 500) -> str:
        return self._invoke(
            "chess_analyze_multiple_pgn",
            {"pgn_strings": str(pgn_strings), "movetime_ms": int(movetime_ms)},
        )

    def _invoke(self, tool_name: str, tool_args: Optional[Dict[str, Any]] = None) -> str:
        tool_args = tool_args or {}
        tool = self.tools.get(tool_name)
        if tool is None:
            raise RuntimeError(f"MCP tool '{tool_name}' not found in registry.")
        result = tool.invoke(tool_args)
        # Many MCP tools return BaseMessage or dict; normalize to string
        if hasattr(result, "content"):
            return str(result.content)
        return str(result)


