"""Lichess API client for fetching games."""

from collections.abc import Iterator
from datetime import datetime

import httpx

from caissa.core.models import Game, GameResult, TimeControlCategory


def classify_time_control(clock: dict | None, speed: str | None) -> TimeControlCategory:
    """Classify time control from Lichess data."""
    if speed:
        speed_map = {
            "ultraBullet": TimeControlCategory.BULLET,
            "bullet": TimeControlCategory.BULLET,
            "blitz": TimeControlCategory.BLITZ,
            "rapid": TimeControlCategory.RAPID,
            "classical": TimeControlCategory.CLASSICAL,
            "correspondence": TimeControlCategory.CORRESPONDENCE,
        }
        return speed_map.get(speed, TimeControlCategory.RAPID)
    return TimeControlCategory.RAPID


def determine_result(winner: str | None, player_color: str) -> GameResult:
    """Determine game result from player's perspective."""
    if winner is None:
        return GameResult.DRAW
    if winner == player_color:
        return GameResult.WIN
    return GameResult.LOSS


class LichessClient:
    """Client for the Lichess API."""

    BASE_URL = "https://lichess.org/api"

    def __init__(self, token: str | None = None):
        self.token = token
        headers = {"Accept": "application/x-ndjson"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.client = httpx.Client(headers=headers, timeout=30.0)

    def fetch_user_games(
        self,
        username: str,
        since: datetime | None = None,
        until: datetime | None = None,
        max_games: int = 100,
        time_controls: list[str] | None = None,
        rated_only: bool = True,
    ) -> Iterator[Game]:
        """Fetch games for a user from Lichess API.

        Yields Game objects as they are streamed from the API.
        """
        params: dict = {
            "max": max_games,
            "clocks": "true",
            "evals": "true",
            "opening": "true",
            "pgnInJson": "true",
        }

        if rated_only:
            params["rated"] = "true"

        if since:
            params["since"] = int(since.timestamp() * 1000)

        if until:
            params["until"] = int(until.timestamp() * 1000)

        if time_controls:
            params["perfType"] = ",".join(time_controls)

        url = f"{self.BASE_URL}/games/user/{username}"

        with self.client.stream("GET", url, params=params) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if line.strip():
                    import json

                    data = json.loads(line)
                    game = self._parse_game(data, username)
                    if game:
                        yield game

    def fetch_game(self, game_id: str) -> Game | None:
        """Fetch a single game by ID."""
        url = f"{self.BASE_URL}/game/export/{game_id}"
        params = {
            "clocks": "true",
            "evals": "true",
            "opening": "true",
            "pgnInJson": "true",
        }

        response = self.client.get(url, params=params)
        if response.status_code == 404:
            return None
        response.raise_for_status()

        import json

        data = json.loads(response.text)

        # For single game, we need to determine the player
        # Use white player as default (caller should know which player they want)
        white_user = data.get("players", {}).get("white", {}).get("user", {}).get("name", "")
        return self._parse_game(data, white_user)

    def _parse_game(self, data: dict, username: str) -> Game | None:
        """Parse a game from Lichess API response."""
        try:
            game_id = data.get("id", "")
            players = data.get("players", {})

            # Determine player color
            white_user = players.get("white", {}).get("user", {})
            black_user = players.get("black", {}).get("user", {})

            white_name = white_user.get("name", "").lower()
            black_name = black_user.get("name", "").lower()
            username_lower = username.lower()

            if white_name == username_lower:
                player_color = "white"
                player_data = players.get("white", {})
                opponent_data = players.get("black", {})
            elif black_name == username_lower:
                player_color = "black"
                player_data = players.get("black", {})
                opponent_data = players.get("white", {})
            else:
                # User not found in game
                return None

            # Extract ratings
            player_rating = player_data.get("rating")
            opponent_rating = opponent_data.get("rating")
            opponent_user = opponent_data.get("user", {})
            opponent_username = opponent_user.get("name")

            # Time control
            clock = data.get("clock")
            speed = data.get("speed")
            time_control_category = classify_time_control(clock, speed)

            if clock:
                initial = clock.get("initial", 0)
                increment = clock.get("increment", 0)
                time_control = f"{initial // 60}+{increment}"
            else:
                time_control = speed or "unknown"

            # Result
            winner = data.get("winner")
            status = data.get("status")
            if status == "draw" or winner is None:
                result = "1/2-1/2"
            elif winner == "white":
                result = "1-0"
            else:
                result = "0-1"

            player_result = determine_result(winner, player_color)

            # Opening
            opening = data.get("opening", {})
            opening_eco = opening.get("eco")
            opening_name = opening.get("name")

            # PGN
            pgn = data.get("pgn", "")

            # Timestamp
            created_at = data.get("createdAt", 0)
            played_at = datetime.fromtimestamp(created_at / 1000)

            return Game(
                id=game_id,
                lichess_url=f"https://lichess.org/{game_id}",
                player_username=username,
                player_color=player_color,
                opponent_username=opponent_username,
                opponent_rating=opponent_rating,
                player_rating=player_rating,
                result=result,
                player_result=player_result,
                time_control=time_control,
                time_control_category=time_control_category,
                opening_eco=opening_eco,
                opening_name=opening_name,
                played_at=played_at,
                pgn=pgn,
            )
        except Exception:
            return None
