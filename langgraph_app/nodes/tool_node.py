from typing import Any, Dict

from langgraph_app.utils.chess_tool import ChessToolWrapper


class ToolNode:
    """Node that routes to chess MCP tools via a simple command string.

    Expects state keys:
    - command: one of ['player_stats', 'recent_matches', 'last_match', 'analyze_recent_game', 'analyze_pgn', 'analyze_game_id', 'analyze_multiple_pgn', 'web_search']
    - args: optional dict of arguments for the command
    """

    def __init__(self, chess_tool: ChessToolWrapper) -> None:
        self.chess_tool = chess_tool

    def handle(self, state: Dict[str, Any]) -> Dict[str, Any]:
        command = str(state.get("command", "")).strip()
        args: Dict[str, Any] = state.get("args", {}) or {}

        if not command:
            return {"tool_result": "No command provided."}

        try:
            if command == "player_stats":
                out = self.chess_tool.player_stats()
            elif command == "recent_matches":
                out = self.chess_tool.recent_matches(int(args.get("limit", 5)))
            elif command == "last_match":
                out = self.chess_tool.last_match()
            elif command == "analyze_recent_game":
                out = self.chess_tool.analyze_recent_game(
                    int(args.get("game_index", 0)), int(args.get("movetime_ms", 500))
                )
            elif command == "analyze_pgn":
                out = self.chess_tool.analyze_pgn(
                    str(args.get("pgn_string", "")), int(args.get("movetime_ms", 500))
                )
            elif command == "analyze_game_id":
                out = self.chess_tool.analyze_game_id(
                    str(args.get("game_id", "")), int(args.get("movetime_ms", 500))
                )
            elif command == "analyze_multiple_pgn":
                out = self.chess_tool.analyze_multiple_pgn(
                    str(args.get("pgn_strings", "")), int(args.get("movetime_ms", 500))
                )
            elif command == "web_search":
                # Access via MCP tool registry directly to avoid adding a separate wrapper type
                tool = getattr(self.chess_tool, "tools", {}).get("web_search")
                if tool is None:
                    out = "web_search tool not available."
                else:
                    out = tool.invoke({"query": str(args.get("query", ""))})
            else:
                out = f"Unknown command: {command}"
        except Exception as e:
            out = f"Error invoking tool: {e}"

        return {"tool_result": out}


