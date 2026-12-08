"""Core Battleship game engine, AI opponent, and online 2-player room manager.

Faithful to the classic 6x6 General (G) vs Captain (C) Battleship rules:
- Ships are hidden across a shared 6x6 grid (rows 0-5, cols 0-5).
- Players take turns firing at coordinates.
- Hits score +1 point and mark the cell with an UPPERCASE role letter ('G' or 'C').
- Misses score 0 points and mark the cell with a lowercase role letter ('g' or 'c').
- The match ends when every hidden ship cell has been struck; highest score wins (or tie).
"""

from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

BOARD_SIZE = 6
COL_LABELS = ["A", "B", "C", "D", "E", "F"]
DEFAULT_FLEET: List[Tuple[str, int]] = [
    ("Battleship", 4),
    ("Cruiser", 3),
    ("Destroyer", 2),
    ("Submarine", 1),
]
ROLE_NAMES = {"G": "General", "C": "Captain"}
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ROOM_TTL_SECONDS = 6 * 60 * 60  # 6 hours


def coord_label(row: int, col: int) -> str:
    """Format a (row, col) coordinate as e.g. 'B3 (2,1)'."""
    return f"{COL_LABELS[col]}{row + 1} ({row},{col})"


@dataclass
class Ship:
    """Represents a hidden ship placed on the 6x6 board."""

    name: str
    size: int
    cells: List[Tuple[int, int]]

    def is_sunk(self, shots: Dict[Tuple[int, int], str]) -> bool:
        return all(cell in shots for cell in self.cells)


class BattleshipGame:
    """State and rules for a single 6x6 General vs Captain Battleship match."""

    def __init__(
        self,
        starting_turn: str = "G",
        fleet: Optional[List[Tuple[str, int]]] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.board_size: int = BOARD_SIZE
        self.fleet_spec: List[Tuple[str, int]] = list(fleet or DEFAULT_FLEET)
        self._rng = rng or random.Random()
        self.ships: List[Ship] = []
        self.ship_cells: Set[Tuple[int, int]] = set()
        self.shots: Dict[Tuple[int, int], str] = {}
        self.scores: Dict[str, int] = {"G": 0, "C": 0}
        self.current_turn: str = starting_turn if starting_turn in ("G", "C") else "G"
        self.game_over: bool = False
        self.winner: Optional[str] = None  # 'G', 'C', or 'TIE'
        self.move_count: int = 0
        self.last_move: Optional[Tuple[int, int]] = None
        self.logs: List[str] = []

        self._place_fleet()
        self.logs.append(
            f"New game started! {ROLE_NAMES[self.current_turn]} ({self.current_turn}) fires first."
        )

    def _place_fleet(self) -> None:
        """Randomly place all ships horizontally or vertically without overlapping."""
        occupied: Set[Tuple[int, int]] = set()
        placed: List[Ship] = []

        for name, size in self.fleet_spec:
            candidates: List[List[Tuple[int, int]]] = []
            # Horizontal placements
            for r in range(self.board_size):
                for c in range(self.board_size - size + 1):
                    cells = [(r, c + i) for i in range(size)]
                    if not any(cell in occupied for cell in cells):
                        candidates.append(cells)
            # Vertical placements (skip duplicates when size == 1)
            if size > 1:
                for r in range(self.board_size - size + 1):
                    for c in range(self.board_size):
                        cells = [(r + i, c) for i in range(size)]
                        if not any(cell in occupied for cell in cells):
                            candidates.append(cells)

            if not candidates:
                raise RuntimeError(f"Could not place ship '{name}' of size {size} on board.")

            chosen = self._rng.choice(candidates)
            occupied.update(chosen)
            placed.append(Ship(name=name, size=size, cells=chosen))

        self.ships = placed
        self.ship_cells = occupied

    @property
    def total_ship_cells(self) -> int:
        return len(self.ship_cells)

    @property
    def hits_remaining(self) -> int:
        return self.total_ship_cells - (self.scores["G"] + self.scores["C"])

    def get_cell_marker(self, row: int, col: int) -> Optional[str]:
        return self.shots.get((row, col))

    def is_valid_move(self, row: int, col: int) -> bool:
        return (
            not self.game_over
            and 0 <= row < self.board_size
            and 0 <= col < self.board_size
            and (row, col) not in self.shots
        )

    def make_move(self, row: int, col: int, role: Optional[str] = None) -> Tuple[bool, str]:
        """Apply a shot at (row, col) for the active player.

        Returns (success, feedback_message).
        """
        if self.game_over:
            return False, "Game is already over."

        active = self.current_turn
        if role is not None and role != active:
            return False, f"Wait for {ROLE_NAMES[active]} ({active}) to play."

        if not (0 <= row < self.board_size and 0 <= col < self.board_size):
            return False, "Invalid coordinates."

        if (row, col) in self.shots:
            return False, f"Cell {coord_label(row, col)} was already targeted."

        is_hit = (row, col) in self.ship_cells
        marker = active.upper() if is_hit else active.lower()
        self.shots[(row, col)] = marker
        self.move_count += 1
        self.last_move = (row, col)

        label = coord_label(row, col)
        player_name = ROLE_NAMES[active]

        if is_hit:
            self.scores[active] += 1
            sunk_ship = next(
                (s for s in self.ships if (row, col) in s.cells and s.is_sunk(self.shots)),
                None,
            )
            if sunk_ship is not None:
                msg = (
                    f"💥 {player_name} ({active}) HIT {label} and SUNK the "
                    f"{sunk_ship.name} ({sunk_ship.size})!"
                )
            else:
                msg = f"🎯 {player_name} ({active}) HIT a ship at {label}!"
        else:
            msg = f"🌊 {player_name} ({active}) missed at {label}."

        self.logs.append(msg)

        # Check end-of-game condition
        all_ships_sunk = self.hits_remaining == 0
        board_full = len(self.shots) >= self.board_size * self.board_size
        if all_ships_sunk or board_full:
            self.game_over = True
            if self.scores["G"] > self.scores["C"]:
                self.winner = "G"
                self.logs.append(
                    f"🏆 Game over! General (G) wins {self.scores['G']}–{self.scores['C']}!"
                )
            elif self.scores["C"] > self.scores["G"]:
                self.winner = "C"
                self.logs.append(
                    f"🏆 Game over! Captain (C) wins {self.scores['C']}–{self.scores['G']}!"
                )
            else:
                self.winner = "TIE"
                self.logs.append(
                    f"🤝 Game over! It's a tie at {self.scores['G']}–{self.scores['C']}!"
                )
        else:
            self.current_turn = "C" if active == "G" else "G"

        return True, msg


def choose_ai_move(
    game: BattleshipGame,
    difficulty: str = "Admiral",
    rng: Optional[random.Random] = None,
) -> Optional[Tuple[int, int]]:
    """Select the next cell for the AI opponent."""
    if game.game_over:
        return None

    local_rng = rng or random.Random()
    available = [
        (r, c)
        for r in range(game.board_size)
        for c in range(game.board_size)
        if (r, c) not in game.shots
    ]
    if not available:
        return None

    if difficulty == "Ensign":
        return local_rng.choice(available)

    # Admiral difficulty: Hunt & Target strategy
    available_set = set(available)

    # Identify hits belonging to ships not yet completely sunk
    active_hits: List[Tuple[int, int]] = []
    for ship in game.ships:
        if not ship.is_sunk(game.shots):
            for cell in ship.cells:
                if cell in game.shots:
                    active_hits.append(cell)

    if active_hits:
        # Check for aligned consecutive hits to finish along a ship's axis
        line_targets: List[Tuple[int, int]] = []
        hit_set = set(active_hits)
        for r, c in active_hits:
            if (r, c + 1) in hit_set or (r, c - 1) in hit_set:
                for nc in (c - 1, c + 1):
                    if (r, nc) in available_set:
                        line_targets.append((r, nc))
            if (r + 1, c) in hit_set or (r - 1, c) in hit_set:
                for nr in (r - 1, r + 1):
                    if (nr, c) in available_set:
                        line_targets.append((nr, c))

        if line_targets:
            return local_rng.choice(line_targets)

        # Otherwise probe orthogonally adjacent unshot cells around active hits
        adjacent: List[Tuple[int, int]] = []
        for r, c in active_hits:
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                cand = (r + dr, c + dc)
                if cand in available_set:
                    adjacent.append(cand)
        if adjacent:
            return local_rng.choice(adjacent)

    # Hunt phase: prefer checkerboard parity cells while multi-cell ships remain
    has_multi_cell_left = any(not s.is_sunk(game.shots) and s.size > 1 for s in game.ships)
    if has_multi_cell_left:
        parity = [cell for cell in available if (cell[0] + cell[1]) % 2 == 0]
        if parity:
            return local_rng.choice(parity)

    return local_rng.choice(available)


@dataclass
class GameRoom:
    """Shared state for an online 2-player Battleship room."""

    code: str
    game: BattleshipGame
    players: Dict[str, Optional[str]] = field(default_factory=lambda: {"G": None, "C": None})
    player_names: Dict[str, str] = field(
        default_factory=lambda: {"G": "General", "C": "Captain"}
    )
    round_number: int = 1
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def role_for(self, player_token: str) -> Optional[str]:
        if self.players["G"] == player_token:
            return "G"
        if self.players["C"] == player_token:
            return "C"
        return None

    @property
    def is_ready(self) -> bool:
        return self.players["G"] is not None and self.players["C"] is not None

    @property
    def player_count(self) -> int:
        return int(self.players["G"] is not None) + int(self.players["C"] is not None)


class RoomManager:
    """Thread-safe in-memory manager for Online 2-Player Rooms."""

    def __init__(self, ttl_seconds: int = ROOM_TTL_SECONDS) -> None:
        self._lock = threading.Lock()
        self._rooms: Dict[str, GameRoom] = {}
        self._ttl_seconds = ttl_seconds

    @staticmethod
    def normalize_code(code: str) -> str:
        return "".join(ch for ch in code.strip().upper() if ch.isalnum())[:8]

    def _prune_expired(self) -> None:
        now = time.time()
        expired = [
            code
            for code, room in self._rooms.items()
            if now - room.updated_at > self._ttl_seconds
        ]
        for code in expired:
            del self._rooms[code]

    def _generate_code(self) -> str:
        for _ in range(100):
            code = "".join(random.choice(ROOM_CODE_ALPHABET) for _ in range(4))
            if code not in self._rooms:
                return code
        return "".join(random.choice(ROOM_CODE_ALPHABET) for _ in range(6))

    def create_room(
        self,
        player_token: str,
        player_name: str = "General",
        preferred_code: Optional[str] = None,
    ) -> GameRoom:
        with self._lock:
            self._prune_expired()
            if preferred_code:
                code = self.normalize_code(preferred_code)
                if not code or code in self._rooms:
                    code = self._generate_code()
            else:
                code = self._generate_code()

            game = BattleshipGame(starting_turn="G")
            room = GameRoom(code=code, game=game)
            room.players["G"] = player_token
            room.player_names["G"] = player_name.strip() or "General"
            room.game.logs.append(
                f"📡 Room {code} created. Waiting for Captain (C) to join..."
            )
            self._rooms[code] = room
            return room

    def get_room(self, code: str) -> Optional[GameRoom]:
        norm = self.normalize_code(code)
        with self._lock:
            self._prune_expired()
            return self._rooms.get(norm)

    def join_room(
        self,
        code: str,
        player_token: str,
        player_name: Optional[str] = None,
    ) -> Tuple[Optional[GameRoom], Optional[str], str]:
        """Join an existing room as an available player or spectator.

        Returns (room, role_or_'SPECTATOR'_or_None, status_message).
        """
        norm = self.normalize_code(code)
        if not norm:
            return None, None, "Please enter a valid room code."

        with self._lock:
            self._prune_expired()
            room = self._rooms.get(norm)
            if room is None:
                return None, None, f"Room '{norm}' was not found. Check the code or create a new room."

            existing_role = room.role_for(player_token)
            if existing_role is not None:
                if player_name and player_name.strip():
                    room.player_names[existing_role] = player_name.strip()
                room.updated_at = time.time()
                return room, existing_role, f"Reconnected to room {norm} as {ROLE_NAMES[existing_role]} ({existing_role})."

            if room.players["G"] is None:
                room.players["G"] = player_token
                room.player_names["G"] = (player_name or "").strip() or "General"
                room.updated_at = time.time()
                room.game.logs.append(f"✅ {room.player_names['G']} joined as General (G)!")
                return room, "G", f"Joined room {norm} as General (G)."

            if room.players["C"] is None:
                room.players["C"] = player_token
                room.player_names["C"] = (player_name or "").strip() or "Captain"
                room.updated_at = time.time()
                room.game.logs.append(
                    f"✅ {room.player_names['C']} joined as Captain (C)! Battle ready!"
                )
                return room, "C", f"Joined room {norm} as Captain (C)."

            room.updated_at = time.time()
            return room, "SPECTATOR", f"Room {norm} already has 2 players. Watching as Spectator."

    def make_move(
        self,
        code: str,
        player_token: str,
        row: int,
        col: int,
    ) -> Tuple[bool, str]:
        norm = self.normalize_code(code)
        with self._lock:
            room = self._rooms.get(norm)
            if room is None:
                return False, f"Room '{norm}' no longer exists."

            role = room.role_for(player_token)
            if role is None:
                return False, "Spectators cannot fire shots."

            if not room.is_ready:
                return False, "Waiting for both General and Captain to join before firing."

            ok, msg = room.game.make_move(row, col, role=role)
            if ok:
                room.updated_at = time.time()
            return ok, msg

    def reset_game(self, code: str, player_token: str) -> Tuple[bool, str]:
        norm = self.normalize_code(code)
        with self._lock:
            room = self._rooms.get(norm)
            if room is None:
                return False, f"Room '{norm}' no longer exists."

            role = room.role_for(player_token)
            if role is None:
                return False, "Only seated players can start a rematch."

            room.round_number += 1
            starting = "C" if room.round_number % 2 == 0 else "G"
            room.game = BattleshipGame(starting_turn=starting)
            room.game.logs.append(
                f"🔄 Round {room.round_number} started by {ROLE_NAMES[role]} ({role})."
            )
            room.updated_at = time.time()
            return True, f"Round {room.round_number} ready!"

    def leave_room(self, code: str, player_token: str) -> None:
        norm = self.normalize_code(code)
        with self._lock:
            room = self._rooms.get(norm)
            if room is None:
                return
            role = room.role_for(player_token)
            if role is not None:
                name = room.player_names.get(role, ROLE_NAMES[role])
                room.players[role] = None
                room.game.logs.append(f"🚪 {name} ({role}) left room {norm}.")
                room.updated_at = time.time()
            if room.player_count == 0:
                del self._rooms[norm]
