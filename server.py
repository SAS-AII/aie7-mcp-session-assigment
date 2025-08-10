from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from tavily import TavilyClient
import os
from typing import Dict, Optional, Any
from dice_roller import DiceRoller
from chess_client import ChessClient
from chess_router import run_chess_action

load_dotenv()

mcp = FastMCP("mcp-server")

# Lazy singletons and configuration for external services (best practice: avoid failing at import time)
_tavily_client: Optional[TavilyClient] = None
_chess_username: Optional[str] = os.getenv("CHESS_USERNAME")
_chess_client: Optional[ChessClient] = None


def _get_tavily_client() -> TavilyClient:
    """Create or return a cached Tavily client. Returns a client or raises a helpful error message."""
    global _tavily_client
    if _tavily_client is not None:
        return _tavily_client

    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        # Return a string error at call sites instead of raising to avoid breaking tests without API key
        raise RuntimeError(
            "TAVILY_API_KEY is not set. Please set the environment variable to use web_search."
        )
    _tavily_client = TavilyClient(api_key)
    return _tavily_client


def _get_chess_client() -> ChessClient:
    """Create or return a cached Chess.com client. Raises a helpful error if username is missing."""
    global _chess_client, _chess_username
    if _chess_client is not None:
        return _chess_client

    if not _chess_username or not str(_chess_username).strip():
        raise RuntimeError(
            "Chess username not configured. Set CHESS_USERNAME environment variable in your .env file."
        )
    _chess_client = ChessClient(_chess_username)
    return _chess_client

@mcp.tool()
def web_search(query: str) -> str:
    """Search the web for information about the given query.

    Parameters:
    - query: The search query

    Example:
    - web_search("What is the capital of France?")
    """
    try:
        client = _get_tavily_client()
    except Exception as e:
        return f"Error: {e}"

    try:
        search_results = client.get_search_context(query=query)
        return search_results
    except Exception as e:
        return f"Error performing web search: {e}"

@mcp.tool()
def roll_dice(notation: str, num_rolls: int = 1) -> str:
    """Roll dice with the given notation.

    Parameters:
    - notation: Dice notation like "2d6+1"
    - num_rolls: Number of times to roll (default 1)

    Example:
    - roll_dice("3d6", 2)
    """
    try:
        roller = DiceRoller(notation, num_rolls)
        return str(roller)
    except Exception as e:
        return f"Error: {e}"



@mcp.tool()
def chess_player_stats() -> str:
    """Get your Chess.com profile and ratings summary.

    Example:
    - chess_player_stats()
    """
    try:
        client = _get_chess_client()
        return run_chess_action(client, "player_stats")
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def chess_recent_matches(limit: int = 5) -> str:
    """List your most recent games.

    Parameters:
    - limit: Number of games to list (default 5)

    Example:
    - chess_recent_matches(3)
    """
    try:
        client = _get_chess_client()
        return run_chess_action(client, "recent_matches", {"limit": int(limit)})
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def chess_last_match() -> str:
    """Show details about your most recent finished game.

    Example:
    - chess_last_match()
    """
    try:
        client = _get_chess_client()
        return run_chess_action(client, "last_match")
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def chess_analyze_recent_game(game_index: int = 0, movetime_ms: int = 500) -> str:
    """Run engine analysis on one of your recent games (0 = latest).

    Parameters:
    - game_index: Which recent game to analyze (0 = latest)
    - movetime_ms: Time per move for engine analysis in milliseconds (default 500)

    Example:
    - chess_analyze_recent_game(0, 700)
    """
    try:
        client = _get_chess_client()
        return run_chess_action(
            client,
            "analyze_recent_game",
            {"game_index": int(game_index), "movetime_ms": int(movetime_ms)},
        )
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def chess_analyze_pgn(pgn_string: str, movetime_ms: int = 500) -> str:
    """Analyze a single PGN string with Stockfish.

    Parameters:
    - pgn_string: The PGN of the game to analyze
    - movetime_ms: Time per move for engine analysis (default 500)

    Example:
    - chess_analyze_pgn("[Event ...] 1. e4 e5 ...", 300)
    """
    if not pgn_string or not str(pgn_string).strip():
        return "Error: 'pgn_string' is required."
    try:
        # Router does not require a chess client for pure PGN analysis
        return run_chess_action(None, "analyze_pgn", {"pgn_string": pgn_string, "movetime_ms": int(movetime_ms)})
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def chess_analyze_game_id(game_id: str, movetime_ms: int = 500) -> str:
    """Analyze a Chess.com game by its game ID using Stockfish.

    Parameters:
    - game_id: The Chess.com game ID (UUID or numeric) from the game's URL
    - movetime_ms: Time per move for engine analysis (default 500)

    Example:
    - chess_analyze_game_id("141227700772", 300)
    """
    if not game_id or not str(game_id).strip():
        return "Error: 'game_id' is required."
    try:
        # Router does not require a chess client for PGN-by-id analysis
        return run_chess_action(
            None,
            "analyze_game_id",
            {"game_id": str(game_id).strip(), "movetime_ms": int(movetime_ms)},
        )
    except Exception as e:
        return f"Error: {e}"


@mcp.tool()
def chess_analyze_multiple_pgn(pgn_strings: str, movetime_ms: int = 500) -> str:
    """Analyze multiple PGNs separated by '---', '###', or triple newlines.

    Parameters:
    - pgn_strings: One or more PGNs separated by a supported delimiter
    - movetime_ms: Time per move for engine analysis (default 500)

    Example:
    - chess_analyze_multiple_pgn("PGN1 --- PGN2", 300)
    """
    if not pgn_strings or not str(pgn_strings).strip():
        return "Error: 'pgn_strings' is required."
    try:
        # Router does not require a chess client for pure PGN analysis
        return run_chess_action(None, "analyze_multiple_pgn", {"pgn_strings": pgn_strings, "movetime_ms": int(movetime_ms)})
    except Exception as e:
        return f"Error: {e}"


# Backward-compatible unified chess tool (discouraged in favor of specific tools above)
@mcp.tool()
def chess(action: str, params: Optional[Dict[str, Any]] = None) -> str:
    """Unified Chess tool (prefer the specific chess_* tools instead).

    Supported actions and params:
    - recent_matches: {"limit": int = 5}
    - last_match: {}
    - player_stats: {}
    - analyze_recent_game: {"game_index": int = 0, "movetime_ms": int = 500}
    - analyze_pgn: {"pgn_string": str, "movetime_ms": int = 500}
    - analyze_multiple_pgn: {"pgn_strings": str, "movetime_ms": int = 500}

    Examples:
    - chess("recent_matches", {"limit": 3})
    - chess("player_stats")
    - chess("analyze_recent_game", {"game_index": 0, "movetime_ms": 700})
    - chess("analyze_pgn", {"pgn_string": "[Event ...] 1. e4 e5 ...", "movetime_ms": 500})
    - chess("analyze_multiple_pgn", {"pgn_strings": "PGN1 --- PGN2"})
    """
    try:
        params = params or {}
        # For PGN-only actions, client may be None. Others require a client.
        if action in {"analyze_pgn", "analyze_multiple_pgn", "analyze_game_id"}:
            return run_chess_action(None, action, params)
        client = _get_chess_client()
        return run_chess_action(client, action, params)
    except Exception as e:
        return f"Error: {e}"

if __name__ == "__main__":
    mcp.run(transport="stdio")