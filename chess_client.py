import requests
import os
from datetime import datetime
from typing import List, Dict, Optional
from chess_analyzer import ChessAnalyzer

class ChessClient:
    def __init__(self, username: str):
        self.username = username.lower()  # Chess.com API is case-sensitive, use lowercase
        self.base_url = "https://api.chess.com/pub"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        # Result code sets based on Chess.com API docs
        self._draw_results = {
            'agreed', 'repetition', 'stalemate', '50move', 'insufficient', 'timevsinsufficient', 'draw'
        }
        # Codes that indicate a loss for the side they appear on
        self._loss_results = {
            'checkmated', 'resigned', 'timeout', 'lose', 'abandoned',
            # Variant-specific decisive results
            'kingofthehill', 'threecheck'
        }

    def _determine_winner_and_result(self, white_result: str, black_result: str):
        """Map Chess.com per-side results to winner and score string.

        Rules:
        - If one side is 'win', that side wins.
        - If one side has a loss code, the other side wins.
        - If either side has a draw code, treat as draw.
        - Otherwise unknown.
        """
        white = (white_result or '').lower()
        black = (black_result or '').lower()

        # Direct 'win' markers
        if white == 'win':
            return 'white', '1-0'
        if black == 'win':
            return 'black', '0-1'

        # Loss markers imply opponent victory
        if white in self._loss_results:
            return 'black', '0-1'
        if black in self._loss_results:
            return 'white', '1-0'

        # Draw markers
        if white in self._draw_results or black in self._draw_results:
            return None, '1/2-1/2'

        return None, 'Unknown'
        
    def get_player_profile(self) -> Dict:
        """Get player profile information"""
        url = f"{self.base_url}/player/{self.username}"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()
    
    def get_recent_games(self, limit: int = 5) -> List[Dict]:
        """Get recent games for the player using monthly archives"""
        from datetime import datetime, timedelta
        
        all_games = []
        
        # First, get available archives
        try:
            archives = self.get_available_archives()
            if not archives:
                return []
            
            # Sort archives by date (most recent first)
            archives.sort(reverse=True)
            
            # Get games from the most recent archives until we have enough
            for archive_url in archives:
                if len(all_games) >= limit:
                    break
                    
                try:
                    response = requests.get(archive_url, headers=self.headers)
                    if response.status_code == 200:
                        games_data = response.json()
                        new_games = games_data.get('games', [])
                        all_games.extend(new_games)
                except Exception as e:
                    print(f"Error fetching archive {archive_url}: {e}")
                    continue
                    
        except Exception as e:
            print(f"Error getting archives: {e}")
            # Fallback: try current and previous month
            now = datetime.now()
            current_month = now.strftime("%Y/%m")
            last_month = (now - timedelta(days=30)).strftime("%Y/%m")
            
            for month in [current_month, last_month]:
                if len(all_games) >= limit:
                    break
                try:
                    url = f"{self.base_url}/player/{self.username}/games/{month}"
                    response = requests.get(url, headers=self.headers)
                    if response.status_code == 200:
                        games_data = response.json()
                        all_games.extend(games_data.get('games', []))
                except:
                    continue
        
        # Sort by date (most recent first) and limit results
        all_games.sort(key=lambda x: x.get('end_time', 0), reverse=True)
        return all_games[:limit]
    
    def get_game_by_id(self, game_id: str) -> Dict:
        """Get specific game details by game ID"""
        url = f"{self.base_url}/game/{game_id}"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()
    
    def get_player_stats(self) -> Dict:
        """Get player statistics"""
        url = f"{self.base_url}/player/{self.username}/stats"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()
    
    def get_available_archives(self) -> List[str]:
        """Get available monthly archives for the player"""
        url = f"{self.base_url}/player/{self.username}/games/archives"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        archives_data = response.json()
        return archives_data.get('archives', [])
    
    def get_current_daily_games(self) -> List[Dict]:
        """Get current daily games the player is playing"""
        url = f"{self.base_url}/player/{self.username}/games"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        games_data = response.json()
        return games_data.get('games', [])
    
    def get_to_move_games(self) -> List[Dict]:
        """Get daily games where it's the player's turn to move"""
        url = f"{self.base_url}/player/{self.username}/games/to-move"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        games_data = response.json()
        return games_data.get('games', [])
    
    def get_game_pgn(self, game_id: str) -> str:
        """Get PGN for a specific game"""
        url = f"{self.base_url}/game/{game_id}/pgn"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.text
    
    def analyze_recent_game(self, game_index: int = 0, movetime_ms: int = 500) -> str:
        """Analyze a recent game using Stockfish engine"""
        try:
            # Get recent games
            games = self.get_recent_games(5)
            if not games or game_index >= len(games):
                return f"No game found at index {game_index}"
            
            game = games[game_index]
            game_id = game.get('uuid')
            
            if not game_id:
                return "Game ID not found"
            
            # Get PGN for the game
            pgn = self.get_game_pgn(game_id)
            
            # Analyze with Stockfish
            analyzer = ChessAnalyzer()
            analysis = analyzer.analyze_pgn_string(pgn, movetime_ms)
            summary = analyzer.get_game_summary(analysis)
            analyzer.close()
            
            # Format the analysis
            result = f"Game Analysis for {self.username}:\n\n"
            
            # Game info
            white_player = game.get('white', {})
            black_player = game.get('black', {})
            if isinstance(white_player, dict):
                white_name = white_player.get('username', 'Unknown')
                white_result = (white_player.get('result', '') or '').lower()
            else:
                white_name = str(white_player)
                white_result = ''
                
            if isinstance(black_player, dict):
                black_name = black_player.get('username', 'Unknown')
                black_result = (black_player.get('result', '') or '').lower()
            else:
                black_name = str(black_player)
                black_result = ''
            
            result += f"White: {white_name}\n"
            result += f"Black: {black_name}\n"
            # Determine winner/draw using standardized mapping
            winner, result_str = self._determine_winner_and_result(white_result, black_result)

            # From user's perspective
            if self.username.lower() == white_name.lower():
                perspective = 'WON' if winner == 'white' else ('LOST' if winner == 'black' else 'DREW')
            else:
                perspective = 'WON' if winner == 'black' else ('LOST' if winner == 'white' else 'DREW')

            result += f"Result: {result_str} ({perspective})\n"
            result += f"Time Control: {game.get('time_control', 'Unknown')}\n\n"
            
            # Analysis summary
            if "error" not in summary:
                result += "Analysis Summary:\n"
                result += f"Total moves: {summary['total_moves']}\n"
                result += f"Best moves: {summary['best_moves']}\n"
                result += f"Good moves: {summary['move_qualities'].get('good', 0)}\n"
                result += f"Inaccuracies: {summary['move_qualities'].get('inaccuracy', 0)}\n"
                result += f"Mistakes: {summary['move_qualities'].get('mistake', 0)}\n"
                result += f"Blunders: {summary['move_qualities'].get('blunder', 0)}\n"
                result += f"Average accuracy: {summary['average_accuracy']} centipawns\n\n"
                
                # Show critical moves
                critical_moves = [m for m in analysis if m.get('quality') in ['blunder', 'mistake']]
                if critical_moves:
                    result += "Critical Moves:\n"
                    for move in critical_moves[:5]:  # Show first 5 critical moves
                        result += f"Move {move['move_number']}: {move['move']} - {move['quality']} ({move['cp_score']})\n"
            else:
                result += f"Analysis error: {summary['error']}\n"
            
            return result
            
        except Exception as e:
            return f"Error analyzing game: {str(e)}"
    
    def format_game_result(self, game: Dict) -> str:
        """Format a single game result for display.

        Chess.com archive JSON does not include a top-level winner/result.
        Each side has a `result` field. The winner's `result` is 'win'.
        Draws are indicated by results like 'agreed', 'repetition', 'stalemate',
        '50move', 'insufficient', or 'timevsinsufficient'.
        """
        white_player = game.get('white', '')
        black_player = game.get('black', '')
        time_class = game.get('time_class', '')
        end_time = game.get('end_time', 0)

        # Convert timestamp to readable date
        if end_time:
            date = datetime.fromtimestamp(end_time).strftime('%Y-%m-%d %H:%M')
        else:
            date = "Unknown"

        # Extract usernames and per-side results
        if isinstance(white_player, dict):
            white_username = white_player.get('username', '')
            white_result = (white_player.get('result', '') or '').lower()
        else:
            white_username = str(white_player)
            white_result = ''

        if isinstance(black_player, dict):
            black_username = black_player.get('username', '')
            black_result = (black_player.get('result', '') or '').lower()
        else:
            black_username = str(black_player)
            black_result = ''

        # Determine winner from per-side results using robust mapping
        winner, result_str = self._determine_winner_and_result(white_result, black_result)

        # Determine perspective outcome
        if self.username.lower() == white_username.lower():
            opponent = black_username
            if winner == 'white':
                outcome = "WON"
            elif winner == 'black':
                outcome = "LOST"
            else:
                outcome = "DREW"
        else:
            opponent = white_username
            if winner == 'black':
                outcome = "WON"
            elif winner == 'white':
                outcome = "LOST"
            else:
                outcome = "DREW"

        return f"{date} - vs {opponent} ({time_class}) - {outcome}"
    
    def get_recent_matches_summary(self, limit: int = 5) -> str:
        """Get a summary of recent matches"""
        try:
            games = self.get_recent_games(limit)
            
            if not games:
                return f"No recent games found for {self.username}"
            
            summary = f"Recent {len(games)} games for {self.username}:\n\n"
            
            for i, game in enumerate(games, 1):
                game_summary = self.format_game_result(game)
                summary += f"{i}. {game_summary}\n"
            
            return summary
            
        except requests.RequestException as e:
            return f"Error fetching games: {str(e)}"
        except Exception as e:
            return f"Unexpected error: {str(e)}"
    
    def get_last_match_details(self) -> str:
        """Get detailed information about the last match.

        Uses per-side results to determine winner/draw as in format_game_result.
        """
        try:
            games = self.get_recent_games(1)
            
            if not games:
                return f"No recent games found for {self.username}"
            
            game = games[0]
            white_player = game.get('white', '')
            black_player = game.get('black', '')
            time_class = game.get('time_class', '')
            time_control = game.get('time_control', '')
            end_time = game.get('end_time', 0)
            
            if end_time:
                date = datetime.fromtimestamp(end_time).strftime('%Y-%m-%d at %H:%M')
            else:
                date = "Unknown date"
            
            # Determine your role and outcome
            if isinstance(white_player, dict):
                white_username = white_player.get('username', '')
                white_result = (white_player.get('result', '') or '').lower()
            else:
                white_username = str(white_player)
                white_result = ''

            if isinstance(black_player, dict):
                black_username = black_player.get('username', '')
                black_result = (black_player.get('result', '') or '').lower()
            else:
                black_username = str(black_player)
                black_result = ''

            winner, result_str = self._determine_winner_and_result(white_result, black_result)

            if self.username.lower() == white_username.lower():
                your_color = "White"
                opponent = black_username
                if winner == 'white':
                    outcome = "WON"
                elif winner == 'black':
                    outcome = "LOST"
                else:
                    outcome = "DREW"
            else:
                your_color = "Black"
                opponent = white_username
                if winner == 'black':
                    outcome = "WON"
                elif winner == 'white':
                    outcome = "LOST"
                else:
                    outcome = "DREW"
            
            details = f"Last Match Details:\n"
            details += f"Date: {date}\n"
            details += f"Opponent: {opponent}\n"
            details += f"You played as: {your_color}\n"
            details += f"Game type: {time_class}\n"
            details += f"Result: {outcome} ({result_str})\n"
            
            if time_control:
                details += f"Time control: {time_control}\n"
            
            return details
            
        except requests.RequestException as e:
            return f"Error fetching last match: {str(e)}"
        except Exception as e:
            return f"Unexpected error: {str(e)}"

if __name__ == "__main__":
    # Test the client
    username = input("Enter your Chess.com username: ")
    client = ChessClient(username)
    
    print("\n=== Recent Games ===")
    print(client.get_recent_matches_summary(3))
    
    print("\n=== Last Match Details ===")
    print(client.get_last_match_details())
