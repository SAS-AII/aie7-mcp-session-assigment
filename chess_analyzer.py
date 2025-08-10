import chess.pgn
import chess.engine
import io
import os
from typing import List, Dict, Optional, Tuple
from pathlib import Path

class ChessAnalyzer:
    def __init__(self, stockfish_path: Optional[str] = None):
        """
        Initialize the chess analyzer with Stockfish engine.
        
        Args:
            stockfish_path: Path to Stockfish executable. If None, will try to find it automatically.
        """
        self.stockfish_path = stockfish_path or self._find_stockfish()
        self.engine = None
        
    def _find_stockfish(self) -> str:
        """Try to find Stockfish executable using env var, PATH, or common locations."""
        import shutil

        # 1) Respect explicit env var first
        env_path = os.getenv("STOCKFISH_PATH")
        if env_path and os.path.exists(env_path):
            return env_path

        # 2) Try PATH
        if shutil.which("stockfish"):
            return "stockfish"

        # 3) Check common installation paths (Windows/macOS/Linux)
        possible_paths = [
            # Windows common
            "stockfish.exe",
            "C:/stockfish/stockfish.exe",
            "C:/Program Files/Stockfish/stockfish.exe",
            "C:/Program Files (x86)/Stockfish/stockfish.exe",
            # Local project vendor folder, if user added binary there
            str(Path("vendor/stockfish/stockfish.exe")),
            str(Path("vendor/stockfish/stockfish")),
            # Linux/macOS common
            "/usr/local/bin/stockfish",
            "/usr/bin/stockfish",
            "/opt/homebrew/bin/stockfish",
        ]

        for path in possible_paths:
            if os.path.exists(path):
                return path

        raise FileNotFoundError(
            "Stockfish engine not found. Set env var STOCKFISH_PATH to the Stockfish executable, "
            "or install Stockfish and ensure 'stockfish' is on PATH. Download: https://stockfishchess.org/download/"
        )
    
    def _get_engine(self):
        """Get or create Stockfish engine instance"""
        if self.engine is None:
            try:
                self.engine = chess.engine.SimpleEngine.popen_uci(self.stockfish_path)
                # Set engine options for better analysis
                self.engine.configure({"Threads": 2, "Hash": 128})
            except Exception as e:
                raise RuntimeError(f"Failed to start Stockfish engine: {e}")
        return self.engine
    
    def analyze_pgn_string(self, pgn_string: str, movetime_ms: int = 500) -> List[Dict]:
        """
        Analyze a PGN string and return move-by-move evaluations.
        
        Args:
            pgn_string: PGN format game string
            movetime_ms: Time limit for engine analysis per move (milliseconds)
            
        Returns:
            List of dictionaries with move analysis
        """
        try:
            # Parse PGN from string, attempt light repairs if first parse fails
            game = chess.pgn.read_game(io.StringIO(pgn_string))
            if game is None:
                repaired = self._repair_pgn(pgn_string)
                game = chess.pgn.read_game(io.StringIO(repaired))
                if game is None:
                    return []
            return self._analyze_game(game, movetime_ms)
        except Exception as e:
            return [{"error": f"Failed to analyze PGN: {str(e)}"}]

    def _repair_pgn(self, pgn_string: str) -> str:
        """Best-effort PGN repair for common formatting issues from single-line inputs."""
        s = pgn_string.strip()
        # Ensure headers are separated by newlines: "][" -> "]\n["
        s = s.replace("][", "]\n[")
        # Ensure a blank line between headers and moves (PGN expects an empty line)
        if "]" in s and "\n\n" not in s:
            # Insert a blank line after the last closing bracket of headers
            last_bracket = s.rfind("]")
            if last_bracket != -1:
                s = s[: last_bracket + 1] + "\n\n" + s[last_bracket + 1 :]
        # Add missing space between a move like "b5" followed immediately by next move number "9."
        # e.g., "b59." -> "b5 9."
        import re
        s = re.sub(r"([a-h][1-8])(?=\d+\.)", r"\1 ", s)
        # Normalize excessive whitespace
        s = re.sub(r"\s+", " ", s)
        # Restore newlines for headers and moves sections
        s = s.replace(" ] ", "]\n").replace(" [", "\n[")
        return s
    
    def _analyze_game(self, game: chess.pgn.Game, movetime_ms: int) -> List[Dict]:
        """Analyze a chess game move by move"""
        results = []
        board = game.board()
        move_number = 1
        
        for node in game.mainline():
            # Get the move and convert to SAN before making it
            move = node.move
            move_san = board.san(move)
            
            # Make the move
            board.push(move)
            
            # Analyze the position
            try:
                engine = self._get_engine()
                info = engine.analyse(
                    board, 
                    chess.engine.Limit(time=movetime_ms / 1000)
                )
                
                # Extract evaluation
                score = info["score"]
                if score.is_mate():
                    cp_score = f"M{score.mate()}" if score.mate() > 0 else f"M{score.mate()}"
                else:
                    # Handle both old and new API
                    try:
                        cp_score = score.score(mate_score=100000)
                    except AttributeError:
                        # New API - score is already in centipawns
                        cp_score = score.white().score(mate_score=100000)
                
                # Get principal variation (best moves)
                pv_moves = info.get("pv", [])
                pv_san = []
                temp_board = board.copy()
                for pv_move in pv_moves[:5]:  # Show first 5 moves of PV
                    if temp_board.is_legal(pv_move):
                        pv_san.append(temp_board.san(pv_move))
                        temp_board.push(pv_move)
                
                # Determine move quality
                quality = self._evaluate_move_quality(cp_score)
                
                results.append({
                    "move_number": move_number,
                    "move": move_san,
                    "fen": board.fen(),
                    "cp_score": cp_score,
                    "quality": quality,
                    "pv": " ".join(pv_san),
                    "color": "white" if board.turn else "black"
                })
                
            except Exception as e:
                results.append({
                    "move_number": move_number,
                    "move": move_san,
                    "error": f"Analysis failed: {str(e)}"
                })
            
            move_number += 1
        
        return results
    
    def _evaluate_move_quality(self, cp_score: int) -> str:
        """Evaluate move quality based on centipawn score"""
        if isinstance(cp_score, str) and cp_score.startswith('M'):
            return "mate" if cp_score.startswith('M') and int(cp_score[1:]) > 0 else "mated"
        
        abs_score = abs(cp_score)
        
        if abs_score < 50:
            return "best"
        elif abs_score < 100:
            return "good"
        elif abs_score < 200:
            return "inaccuracy"
        elif abs_score < 300:
            return "mistake"
        else:
            return "blunder"
    
    def get_game_summary(self, analysis: List[Dict]) -> Dict:
        """Generate a summary of the game analysis"""
        if not analysis:
            return {"error": "No analysis data available"}
        
        # Count move qualities
        qualities = {}
        total_moves = len(analysis)
        white_moves = []
        black_moves = []
        
        for move in analysis:
            if "error" in move:
                continue
                
            quality = move.get("quality", "unknown")
            qualities[quality] = qualities.get(quality, 0) + 1
            
            # Separate moves by color
            if move.get("color") == "white":
                white_moves.append(move)
            else:
                black_moves.append(move)
        
        # Calculate average accuracy
        valid_moves = [m for m in analysis if "cp_score" in m and isinstance(m["cp_score"], int)]
        if valid_moves:
            avg_accuracy = sum(abs(m["cp_score"]) for m in valid_moves) / len(valid_moves)
        else:
            avg_accuracy = 0
        
        return {
            "total_moves": total_moves,
            "move_qualities": qualities,
            "average_accuracy": round(avg_accuracy, 1),
            "white_moves": len(white_moves),
            "black_moves": len(black_moves),
            "best_moves": qualities.get("best", 0),
            "blunders": qualities.get("blunder", 0),
            "mistakes": qualities.get("mistake", 0)
        }
    
    def close(self):
        """Close the engine connection"""
        if self.engine:
            self.engine.quit()
            self.engine = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

if __name__ == "__main__":
    # Test the analyzer
    test_pgn = """
[Event "Test Game"]
[Site "Test"]
[Date "2024.01.01"]
[Result "1-0"]
[White "Player1"]
[Black "Player2"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 d6 8. c3 O-O 9. h3 Nb8 10. d4 Nbd7 11. Nbd2 Bb7 12. Bc2 Re8 13. Nf1 Bf8 14. Ng3 g6 15. a4 c5 16. d5 c4 17. Bg5 h6 18. Be3 Nc5 19. Qd2 Nh7 20. Bh6 Bxh6 21. Qxh6 Qf6 22. Qxf6 Nxf6 23. axb5 axb5 24. Rxa8 Bxa8 25. Ra1 Bb7 26. Ra7 Bc8 27. Nf5 gxf5 28. exf5 Nh5 29. g4 Nf4 30. Bxf4 exf4 31. f6 Nf8 32. Rxc7 1-0
"""
    
    try:
        analyzer = ChessAnalyzer()
        analysis = analyzer.analyze_pgn_string(test_pgn, movetime_ms=100)
        summary = analyzer.get_game_summary(analysis)
        
        print("Game Analysis Summary:")
        print(f"Total moves: {summary['total_moves']}")
        print(f"Move qualities: {summary['move_qualities']}")
        print(f"Average accuracy: {summary['average_accuracy']}")
        
        print("\nFirst 5 moves analysis:")
        for move in analysis[:5]:
            print(f"Move {move['move_number']}: {move['move']} - {move['quality']} ({move['cp_score']})")
            
    except Exception as e:
        print(f"Error: {e}")
        print("Please install Stockfish: https://stockfishchess.org/download/")
