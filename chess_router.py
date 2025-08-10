from typing import Any, Dict, Optional, List
import requests
from chess_analyzer import ChessAnalyzer


def _format_player_stats(chess_client) -> str:
    try:
        stats = chess_client.get_player_stats()
        profile = chess_client.get_player_profile()

        result = f"Chess.com Profile for {chess_client.username}:\n\n"
        if 'name' in profile:
            result += f"Name: {profile['name']}\n"
        if 'title' in profile:
            result += f"Title: {profile['title']}\n"
        if 'country' in profile:
            result += f"Country: {profile['country']}\n"

        result += "\nRatings:\n"
        if 'chess_daily' in stats:
            result += f"Daily: {stats['chess_daily']['last']['rating']}\n"
        if 'chess_rapid' in stats:
            result += f"Rapid: {stats['chess_rapid']['last']['rating']}\n"
        if 'chess_blitz' in stats:
            result += f"Blitz: {stats['chess_blitz']['last']['rating']}\n"
        if 'chess_bullet' in stats:
            result += f"Bullet: {stats['chess_bullet']['last']['rating']}\n"
        return result
    except Exception as e:
        return f"Error fetching chess stats: {str(e)}"


def _format_analysis(summary: Dict[str, Any], analysis: List[Dict[str, Any]]) -> str:
    if isinstance(summary, dict) and "error" in summary:
        return f"Analysis error: {summary['error']}\n"

    result = "Analysis Summary:\n"
    result += f"Total moves: {summary.get('total_moves', 0)}\n"
    result += f"Best moves: {summary.get('best_moves', 0)}\n"
    mq = summary.get('move_qualities', {}) or {}
    result += f"Good moves: {mq.get('good', 0)}\n"
    result += f"Inaccuracies: {mq.get('inaccuracy', 0)}\n"
    result += f"Mistakes: {mq.get('mistake', 0)}\n"
    result += f"Blunders: {mq.get('blunder', 0)}\n"
    result += f"Average accuracy: {summary.get('average_accuracy', 0)} centipawns\n\n"

    critical_moves = [m for m in analysis if m.get('quality') in ['blunder', 'mistake']]
    if critical_moves:
        result += "Critical Moves:\n"
        for move in critical_moves[:5]:
            result += f"Move {move['move_number']}: {move['move']} - {move['quality']} ({move.get('cp_score')})\n"
        result += "\n"

    result += "Move-by-Move (first 10):\n"
    for move in analysis[:10]:
        if 'error' not in move:
            result += f"{move['move_number']}: {move['move']} ({move.get('quality')})\n"
    return result


def run_chess_action(chess_client, action: str, params: Optional[Dict[str, Any]] = None) -> str:
    params = params or {}
    if action == "recent_matches":
        limit = int(params.get("limit", 5))
        return chess_client.get_recent_matches_summary(limit)

    if action == "last_match":
        return chess_client.get_last_match_details()

    if action == "player_stats":
        return _format_player_stats(chess_client)

    if action == "analyze_recent_game":
        game_index = int(params.get("game_index", 0))
        movetime_ms = int(params.get("movetime_ms", 500))
        return chess_client.analyze_recent_game(game_index, movetime_ms)

    if action == "analyze_pgn":
        pgn_string = str(params.get("pgn_string", ""))
        if not pgn_string.strip():
            return "Error: 'pgn_string' is required."
        movetime_ms = int(params.get("movetime_ms", 500))
        analyzer = ChessAnalyzer()
        analysis = analyzer.analyze_pgn_string(pgn_string, movetime_ms)
        summary = analyzer.get_game_summary(analysis)
        analyzer.close()
        return _format_analysis(summary, analysis)

    if action == "analyze_game_id":
        game_id = str(params.get("game_id", ""))
        if not game_id.strip():
            return "Error: 'game_id' is required."
        movetime_ms = int(params.get("movetime_ms", 500))

        try:
            url = f"https://api.chess.com/pub/game/{game_id}/pgn"
            response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
            response.raise_for_status()
            pgn_string = response.text
        except Exception as e:
            return f"Error fetching PGN: {str(e)}"

        analyzer = ChessAnalyzer()
        analysis = analyzer.analyze_pgn_string(pgn_string, movetime_ms)
        summary = analyzer.get_game_summary(analysis)
        analyzer.close()
        return _format_analysis(summary, analysis)

    if action == "analyze_multiple_pgn":
        pgn_strings = str(params.get("pgn_strings", ""))
        if not pgn_strings.strip():
            return "Error: 'pgn_strings' is required."
        movetime_ms = int(params.get("movetime_ms", 500))

        separators = ['---', '###', '\n\n\n']
        pgn_list: List[str] = []
        for sep in separators:
            if sep in pgn_strings:
                pgn_list = [pgn.strip() for pgn in pgn_strings.split(sep) if pgn.strip()]
                break
        if not pgn_list:
            pgn_list = [pgn_strings]

        analyzer = ChessAnalyzer()
        out = [f"Analyzing {len(pgn_list)} game(s)...\n"]
        for idx, pgn in enumerate(pgn_list, start=1):
            out.append(f"=== GAME {idx} ===\n")
            analysis = analyzer.analyze_pgn_string(pgn, movetime_ms)
            summary = analyzer.get_game_summary(analysis)
            out.append(_format_analysis(summary, analysis))
            out.append("\n")
        analyzer.close()
        return "".join(out)

    return (
        "Error: Unknown action. Supported: "
        "recent_matches, last_match, player_stats, analyze_recent_game, analyze_pgn, analyze_game_id, analyze_multiple_pgn."
    )
