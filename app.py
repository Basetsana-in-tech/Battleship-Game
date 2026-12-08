"""Battleship: Captain vs. General — Self-Contained Streamlit Web Edition.

Drop-in single-file app.py ready for Streamlit Community Cloud.
Includes:
- Realistic animated 6x6 ocean swells, sunlit caustics, and persistent hit smoke
- Exact 2023 Captain (C) vs. General (G) shared-board rules & wire protocol
- Top Hit/Miss rules bar, crosshair aim, turn splash banner, and naval soundtrack
- Settings dropdown (Sea Colour, Water Markers, Music, SFX, 2023 Wire Log)
- Local 2-Player (Same Screen) AND Online 2-Player Rooms (?room=XXXX live sync)
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from datetime import datetime
import html
from pathlib import Path
import random
import threading
import time
from typing import Dict, List, Literal, Optional, Tuple

import streamlit as st
import streamlit.components.v1 as components


# ==================== game/engine.py ====================
Role = Literal["C", "G"]
Winner = Optional[Literal["C", "G", "TIE"]]

BOARD_SIZE = 6

# Classic 6x6 fleet totaling 10 ship cells so both decisive wins and 5-5 ties
# (handled by the original 2023 client) are possible.
FLEET_SPECS: List[Tuple[str, str, int]] = [
    ("battleship", "Battleship", 4),
    ("cruiser", "Cruiser", 3),
    ("destroyer", "Destroyer", 2),
    ("submarine", "Submarine", 1),
]

TOTAL_SHIP_CELLS = sum(length for _, _, length in FLEET_SPECS)


def role_name(role: Role) -> str:
    return "Captain" if role == "C" else "General"


def other_role(role: Role) -> Role:
    return "G" if role == "C" else "C"


@dataclass
class Ship:
    ship_id: str
    name: str
    length: int
    cells: List[Tuple[int, int]]
    hits: int = 0
    sunk: bool = False
    sunk_by: Optional[Role] = None


@dataclass
class Cell:
    row: int
    col: int
    fired_by: Optional[Role] = None
    hit: bool = False
    ship_id: Optional[str] = None
    move_order: Optional[int] = None

    @property
    def marker(self) -> str:
        """Return 'C'/'c'/'G'/'g' matching the 2023 client iconography."""
        if self.fired_by is None:
            return ""
        return self.fired_by.upper() if self.hit else self.fired_by.lower()


@dataclass
class LogEntry:
    timestamp: str
    text: str
    protocol: str
    kind: Literal["info", "hit", "miss", "sunk", "error", "gameover"] = "info"


@dataclass
class MoveOutcome:
    valid: bool
    reason: str = ""
    role: Optional[Role] = None
    row: int = -1
    col: int = -1
    hit: bool = False
    sunk_ship: Optional[str] = None
    protocol_messages: List[str] = field(default_factory=list)


class BattleshipGame:
    """Stateful 6x6 Captain vs. General game instance."""

    def __init__(
        self,
        starting_role: Optional[Role] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.size: int = BOARD_SIZE
        self._rng = rng or random.Random()
        self.ships: List[Ship] = self._place_fleet()
        self.board: List[List[Cell]] = self._build_board()
        self.current_turn: Role = starting_role or self._rng.choice(["C", "G"])
        self.scores: Dict[Role, int] = {"C": 0, "G": 0}
        self.shots: Dict[Role, int] = {"C": 0, "G": 0}
        self.hits: Dict[Role, int] = {"C": 0, "G": 0}
        self.move_count: int = 0
        self.last_move: Optional[Tuple[int, int]] = None
        self.game_over: bool = False
        self.winner: Winner = None
        self.logs: List[LogEntry] = []

        self._append_log(
            text=f"New game initialized. {role_name(self.current_turn)} ({self.current_turn}) fires first.",
            protocol=f"new game,{self.current_turn}",
            kind="info",
        )

    def _place_fleet(self) -> List[Ship]:
        for _ in range(200):
            occupied = set()
            placed: List[Ship] = []
            ok = True

            for ship_id, name, length in FLEET_SPECS:
                candidates: List[List[Tuple[int, int]]] = []
                for r in range(self.size):
                    for c in range(self.size):
                        # Horizontal placement
                        if c + length <= self.size:
                            coords = [(r, c + k) for k in range(length)]
                            if not any(pos in occupied for pos in coords):
                                candidates.append(coords)
                        # Vertical placement (avoid duplicate for 1-cell sub)
                        if length > 1 and r + length <= self.size:
                            coords = [(r + k, c) for k in range(length)]
                            if not any(pos in occupied for pos in coords):
                                candidates.append(coords)

                if not candidates:
                    ok = False
                    break

                chosen = self._rng.choice(candidates)
                occupied.update(chosen)
                placed.append(Ship(ship_id=ship_id, name=name, length=length, cells=chosen))

            if ok:
                return placed

        raise RuntimeError("Could not place fleet on 6x6 board.")

    def _build_board(self) -> List[List[Cell]]:
        lookup: Dict[Tuple[int, int], str] = {}
        for ship in self.ships:
            for pos in ship.cells:
                lookup[pos] = ship.ship_id

        return [
            [
                Cell(row=r, col=c, ship_id=lookup.get((r, c)))
                for c in range(self.size)
            ]
            for r in range(self.size)
        ]

    def _append_log(
        self,
        text: str,
        protocol: str,
        kind: Literal["info", "hit", "miss", "sunk", "error", "gameover"] = "info",
    ) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append(LogEntry(timestamp=stamp, text=text, protocol=protocol, kind=kind))

    def sunk_ship_ids(self) -> set[str]:
        return {s.ship_id for s in self.ships if s.sunk}

    def remaining_ship_cells(self) -> int:
        return TOTAL_SHIP_CELLS - (self.scores["C"] + self.scores["G"])

    def accuracy(self, role: Role) -> int:
        if self.shots[role] == 0:
            return 0
        return round((self.hits[role] / self.shots[role]) * 100)

    def make_move(self, role: Role, row: int, col: int) -> MoveOutcome:
        if self.game_over:
            self._append_log("Invalid Move — game is already over.", "invalid move", "error")
            return MoveOutcome(
                valid=False,
                reason="Game is already over.",
                protocol_messages=["invalid move"],
            )

        if role != self.current_turn:
            msg = f"Invalid Move — waiting for {role_name(self.current_turn)} ({self.current_turn})."
            self._append_log(msg, "invalid move", "error")
            return MoveOutcome(
                valid=False,
                reason=f"It is {role_name(self.current_turn)}'s turn.",
                protocol_messages=["invalid move"],
            )

        if not (0 <= row < self.size and 0 <= col < self.size):
            self._append_log(f"Invalid Move — ({row},{col}) out of range.", "invalid move", "error")
            return MoveOutcome(
                valid=False,
                reason="Coordinates must be between 0 and 5.",
                protocol_messages=["invalid move"],
            )

        cell = self.board[row][col]
        if cell.fired_by is not None:
            self._append_log(
                f"Invalid Move — sector ({row},{col}) already targeted.",
                "invalid move",
                "error",
            )
            return MoveOutcome(
                valid=False,
                reason=f"Sector ({row}, {col}) has already been fired upon.",
                protocol_messages=["invalid move"],
            )

        self.move_count += 1
        cell.fired_by = role
        cell.move_order = self.move_count
        self.shots[role] += 1
        self.last_move = (row, col)

        hit = cell.ship_id is not None
        cell.hit = hit
        sunk_ship_name: Optional[str] = None

        if hit:
            self.scores[role] += 1
            self.hits[role] += 1
            for ship in self.ships:
                if ship.ship_id == cell.ship_id:
                    ship.hits += 1
                    if ship.hits >= ship.length:
                        ship.sunk = True
                        ship.sunk_by = role
                        sunk_ship_name = ship.name
                    break

        protocol_valid = (
            f"valid move,{role},{row},{col},{self.scores['C']},{self.scores['G']}"
        )
        protocol_messages = [protocol_valid]

        if hit and sunk_ship_name:
            self._append_log(
                text=f"{role_name(role)} ({role}) HIT ({row},{col}) and SUNK the {sunk_ship_name}! Score C:{self.scores['C']} – G:{self.scores['G']}",
                protocol=protocol_valid,
                kind="sunk",
            )
        elif hit:
            self._append_log(
                text=f"{role_name(role)} ({role}) scored a HIT at ({row},{col})! Score C:{self.scores['C']} – G:{self.scores['G']}",
                protocol=protocol_valid,
                kind="hit",
            )
        else:
            self._append_log(
                text=f"{role_name(role)} ({role}) missed at ({row},{col}).",
                protocol=protocol_valid,
                kind="miss",
            )

        all_sunk = all(ship.sunk for ship in self.ships)
        all_fired = self.move_count >= self.size * self.size

        if all_sunk or all_fired:
            self.game_over = True
            if self.scores["C"] > self.scores["G"]:
                self.winner = "C"
                winner_token = "C"
                summary = f"Game over! The winner is Captain (C) ({self.scores['C']}–{self.scores['G']})."
            elif self.scores["G"] > self.scores["C"]:
                self.winner = "G"
                winner_token = "G"
                summary = f"Game over! The winner is General (G) ({self.scores['G']}–{self.scores['C']})."
            else:
                self.winner = "TIE"
                winner_token = "tie"
                summary = f"Game over! There's no winner, it's a tie ({self.scores['C']}–{self.scores['G']})."

            gameover_proto = f"game over,{winner_token}"
            protocol_messages.append(gameover_proto)
            self._append_log(text=summary, protocol=gameover_proto, kind="gameover")
        else:
            self.current_turn = other_role(role)

        return MoveOutcome(
            valid=True,
            role=role,
            row=row,
            col=col,
            hit=hit,
            sunk_ship=sunk_ship_name,
            protocol_messages=protocol_messages,
        )


# ==================== game/rooms.py ====================
RoomStatus = Literal["waiting", "playing", "closed"]

_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_ROOM_TTL_SECONDS = 6 * 60 * 60  # 6 hours


@dataclass
class PlayerSlot:
    role: Role
    name: str
    joined_at: float = field(default_factory=time.time)


@dataclass
class GameRoom:
    code: str
    status: RoomStatus = "waiting"
    players: Dict[Role, PlayerSlot] = field(default_factory=dict)
    game: Optional[BattleshipGame] = None
    round_number: int = 1
    match_wins: Dict[Role, int] = field(default_factory=lambda: {"C": 0, "G": 0})
    ties: int = 0
    play_again_votes: Dict[Role, bool] = field(default_factory=dict)
    exited_by: Optional[Role] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    version: int = 0

    def touch(self) -> None:
        self.updated_at = time.time()
        self.version += 1

    def player_display(self, role: Role) -> str:
        slot = self.players.get(role)
        if not slot:
            return f"Waiting for {role_name(role)}..."
        return slot.name


class RoomManager:
    """Manages active 2-player online rooms safely across Streamlit threads."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._rooms: Dict[str, GameRoom] = {}

    def _prune_stale(self) -> None:
        now = time.time()
        stale = [
            code
            for code, room in self._rooms.items()
            if (now - room.updated_at) > _ROOM_TTL_SECONDS
        ]
        for code in stale:
            del self._rooms[code]

    def _generate_code(self) -> str:
        for _ in range(100):
            code = "".join(random.choices(_CODE_ALPHABET, k=4))
            if code not in self._rooms:
                return code
        return "".join(random.choices(_CODE_ALPHABET, k=6))

    def create_room(self, captain_name: str) -> GameRoom:
        with self._lock:
            self._prune_stale()
            clean_name = (captain_name or "").strip()[:24] or "Captain"
            code = self._generate_code()
            room = GameRoom(code=code, status="waiting")
            room.players["C"] = PlayerSlot(role="C", name=clean_name)
            room.touch()
            self._rooms[code] = room
            return room

    def join_room(self, code: str, general_name: str) -> Tuple[Optional[GameRoom], str]:
        with self._lock:
            self._prune_stale()
            norm = (code or "").strip().upper()
            room = self._rooms.get(norm)
            if room is None:
                return None, f"Room '{norm or '?'}' not found. Check the 4-character code."
            if room.status == "closed":
                return None, f"Room '{norm}' has already been closed."
            if "G" in room.players:
                return None, f"Room '{norm}' already has two players."

            clean_name = (general_name or "").strip()[:24] or "General"
            room.players["G"] = PlayerSlot(role="G", name=clean_name)
            room.status = "playing"
            room.game = BattleshipGame(starting_role="C")
            room.game._append_log(
                text=f"Server Successfully Connected — {room.player_display('C')} (C) vs. {clean_name} (G).",
                protocol="connected",
                kind="info",
            )
            room.touch()
            return room, ""

    def get_room(self, code: str) -> Optional[GameRoom]:
        with self._lock:
            self._prune_stale()
            return self._rooms.get((code or "").strip().upper())

    def list_open_rooms(self) -> List[GameRoom]:
        with self._lock:
            self._prune_stale()
            waiting = [r for r in self._rooms.values() if r.status == "waiting"]
            waiting.sort(key=lambda r: r.created_at, reverse=True)
            return waiting[:8]

    def submit_move(
        self, code: str, role: Role, row: int, col: int
    ) -> Tuple[Optional[MoveOutcome], str]:
        with self._lock:
            room = self._rooms.get((code or "").strip().upper())
            if room is None:
                return None, "Room not found."
            if room.status != "playing" or room.game is None:
                return None, "Match is not active yet."

            was_over = room.game.game_over
            outcome = room.game.make_move(role, row, col)
            if outcome.valid:
                if room.game.game_over and not was_over:
                    if room.game.winner == "C":
                        room.match_wins["C"] += 1
                    elif room.game.winner == "G":
                        room.match_wins["G"] += 1
                    elif room.game.winner == "TIE":
                        room.ties += 1
                room.touch()
            return outcome, outcome.reason

    def vote_play_again(self, code: str, role: Role, play_again: bool) -> Optional[GameRoom]:
        with self._lock:
            room = self._rooms.get((code or "").strip().upper())
            if room is None or room.game is None:
                return None

            if not play_again:
                room.status = "closed"
                room.exited_by = role
                room.game._append_log(
                    text=f"{role_name(role)} ({role}) chose not to play again. Game exited.",
                    protocol="exit game",
                    kind="error",
                )
                room.touch()
                return room

            room.play_again_votes[role] = True
            room.game._append_log(
                text=f"{role_name(role)} ({role}) voted YES to play again.",
                protocol="play again,y",
                kind="info",
            )

            if room.play_again_votes.get("C") and room.play_again_votes.get("G"):
                room.round_number += 1
                next_starter: Role = "G" if room.round_number % 2 == 0 else "C"
                room.game = BattleshipGame(starting_role=next_starter)
                room.play_again_votes.clear()
                room.game._append_log(
                    text=f"Round {room.round_number} started! {role_name(next_starter)} ({next_starter}) fires first.",
                    protocol=f"new game,{next_starter}",
                    kind="info",
                )

            room.touch()
            return room

    def exit_room(self, code: str, role: Role) -> Optional[GameRoom]:
        with self._lock:
            room = self._rooms.get((code or "").strip().upper())
            if room is None:
                return None
            room.status = "closed"
            room.exited_by = role
            if room.game is not None:
                room.game._append_log(
                    text=f"Someone decided to exit the game ({role_name(role)} left).",
                    protocol="exit game",
                    kind="error",
                )
            room.touch()
            return room


# ==================== game/styles.py ====================
THEME_OPTIONS = ["Ocean Teal", "Rose Pink", "Battleship Gray"]

_THEMES: Dict[str, Dict[str, str]] = {
    "Ocean Teal": {
        "bg": "#071b20",
        "bg_subtle": "#0e343c",
        "surface": "rgba(9, 28, 34, 0.90)",
        "surface_alt": "rgba(18, 52, 60, 0.72)",
        "ink": "#edf6f7",
        "ink_muted": "#8bbbc0",
        "border": "rgba(94, 198, 206, 0.28)",
        "accent": "#419399",
        "accent_strong": "#2d757a",
        "ocean_tile": "#13424b",
        "ocean_tile_hover": "#1d5d69",
        "ocean_tile_border": "rgba(125, 222, 230, 0.30)",
        "ocean_tile_text": "rgba(216, 245, 248, 0.55)",
    },
    "Rose Pink": {
        "bg": "#1e0f16",
        "bg_subtle": "#3a1c29",
        "surface": "rgba(32, 15, 24, 0.90)",
        "surface_alt": "rgba(62, 28, 43, 0.72)",
        "ink": "#fdf3f6",
        "ink_muted": "#d6a4b5",
        "border": "rgba(235, 142, 172, 0.30)",
        "accent": "#c96484",
        "accent_strong": "#a44b67",
        "ocean_tile": "#4a2434",
        "ocean_tile_hover": "#663147",
        "ocean_tile_border": "rgba(240, 165, 190, 0.30)",
        "ocean_tile_text": "rgba(248, 218, 229, 0.58)",
    },
    "Battleship Gray": {
        "bg": "#11161b",
        "bg_subtle": "#202830",
        "surface": "rgba(20, 26, 32, 0.90)",
        "surface_alt": "rgba(38, 47, 56, 0.74)",
        "ink": "#eff3f6",
        "ink_muted": "#9fb0c0",
        "border": "rgba(164, 182, 200, 0.28)",
        "accent": "#687d92",
        "accent_strong": "#4f6275",
        "ocean_tile": "#29333d",
        "ocean_tile_hover": "#394754",
        "ocean_tile_border": "rgba(178, 196, 214, 0.28)",
        "ocean_tile_text": "rgba(216, 227, 238, 0.55)",
    },
}


def build_theme_css(theme_name: str) -> str:
    t = _THEMES.get(theme_name, _THEMES["Ocean Teal"])
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=JetBrains+Mono:wght@500;700&family=Space+Grotesk:wght@700;800&display=swap');

:root {{
    --bs-bg: {t['bg']};
    --bs-bg-subtle: {t['bg_subtle']};
    --bs-surface: {t['surface']};
    --bs-surface-alt: {t['surface_alt']};
    --bs-ink: {t['ink']};
    --bs-ink-muted: {t['ink_muted']};
    --bs-border: {t['border']};
    --bs-accent: {t['accent']};
    --bs-accent-strong: {t['accent_strong']};
    --bs-ocean: {t['ocean_tile']};
    --bs-ocean-hover: {t['ocean_tile_hover']};
    --bs-ocean-border: {t['ocean_tile_border']};
    --bs-ocean-text: {t['ocean_tile_text']};
}}

.stApp {{
    background: radial-gradient(ellipse at 50% 20%, var(--bs-bg-subtle) 0%, var(--bs-bg) 75%);
    color: var(--bs-ink);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}}

#MainMenu {{ visibility: hidden; }}
footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{ background: transparent !important; }}

.block-container {{
    max-width: 1080px !important;
    padding-top: 1rem !important;
    padding-bottom: 2rem !important;
}}

/* Dark translucent naval HUD cards */
.bs-card {{
    background: var(--bs-surface);
    color: var(--bs-ink);
    border: 1px solid var(--bs-border);
    border-radius: 14px;
    padding: 0.95rem 1.1rem;
    box-shadow: 0 12px 28px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.06);
    margin-bottom: 0.85rem;
}}

.bs-card-title {{
    font-family: 'Space Grotesk', sans-serif;
    font-size: 0.78rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--bs-ink-muted);
    margin: 0 0 0.6rem 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
}}

/* Scoreboard */
.bs-scores {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.75rem;
    margin-bottom: 0.8rem;
}}

.bs-score-box {{
    background: var(--bs-surface);
    color: var(--bs-ink);
    border: 1px solid var(--bs-border);
    border-radius: 12px;
    padding: 0.85rem 1rem;
    box-shadow: 0 8px 22px rgba(0, 0, 0, 0.35);
}}

.bs-score-box.active-cap {{
    border-color: #eab354;
    background: linear-gradient(135deg, rgba(234, 179, 84, 0.2), rgba(9, 28, 34, 0.92));
    box-shadow: 0 0 22px rgba(234, 179, 84, 0.25);
}}

.bs-score-box.active-gen {{
    border-color: #ef6351;
    background: linear-gradient(135deg, rgba(239, 99, 81, 0.2), rgba(9, 28, 34, 0.92));
    box-shadow: 0 0 22px rgba(239, 99, 81, 0.25);
}}

.bs-score-header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.35rem;
}}

.bs-role-badge {{
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 800;
    font-size: 0.76rem;
    padding: 0.16rem 0.55rem;
    border-radius: 999px;
    letter-spacing: 0.05em;
}}

.bs-role-badge.cap {{ background: #eab354; color: #1b1000; }}
.bs-role-badge.gen {{ background: #ef6351; color: #ffffff; }}

.bs-turn-tag {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    font-weight: 700;
    color: #ffd57e;
}}

.bs-score-name {{
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--bs-ink-muted);
}}

.bs-score-num {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 2rem;
    font-weight: 800;
    line-height: 1.08;
    color: #ffffff;
}}

.bs-score-meta {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    color: var(--bs-ink-muted);
    margin-top: 0.2rem;
}}

.bs-status-bar {{
    background: var(--bs-surface-alt);
    color: #ffffff;
    border: 1px solid var(--bs-border);
    border-radius: 10px;
    padding: 0.6rem 0.9rem;
    margin-bottom: 0.8rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    font-size: 0.86rem;
    font-weight: 600;
}}

.bs-status-bar.gameover {{
    border-color: #eab354;
    background: rgba(234, 179, 84, 0.16);
}}

.bs-status-coord {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.76rem;
    color: var(--bs-ink-muted);
}}

/* 6x6 Ocean Battle Grid (Online Room) */
.bs-board-header-row {{
    display: grid;
    grid-template-columns: 28px repeat(6, 1fr);
    gap: 6px;
    margin-bottom: 4px;
}}

.bs-axis-label, .bs-row-label {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--bs-ink-muted);
    text-align: center;
    user-select: none;
}}

.bs-row-label {{
    height: 62px;
    display: flex;
    align-items: center;
    justify-content: center;
}}

.st-key-board_grid {{
    background: linear-gradient(180deg, rgba(5, 18, 22, 0.84) 0%, rgba(4, 13, 17, 0.94) 100%);
    border: 2px solid var(--bs-border);
    border-radius: 16px;
    padding: 0.85rem 0.9rem 0.9rem 0.55rem;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.55), inset 0 0 36px rgba(0, 0, 0, 0.55);
}}

.st-key-board_grid div[data-testid="stHorizontalBlock"] {{
    gap: 0.35rem !important;
    margin-bottom: 0.35rem !important;
}}

.st-key-board_grid div[data-testid="stVerticalBlock"] {{ gap: 0 !important; }}
.st-key-board_grid .stElementContainer,
.st-key-board_grid div[data-testid="stMarkdownContainer"] {{
    margin: 0 !important;
    padding: 0 !important;
    line-height: 1 !important;
}}

.st-key-board_grid button {{
    height: 62px !important;
    min-height: 62px !important;
    max-height: 62px !important;
    box-sizing: border-box !important;
    padding: 0 !important;
    border-radius: 9px !important;
    background: radial-gradient(circle at 50% 40%, var(--bs-ocean-hover) 0%, var(--bs-ocean) 100%) !important;
    border: 1px solid var(--bs-ocean-border) !important;
    color: var(--bs-ocean-text) !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    cursor: crosshair !important;
    transition: transform 0.12s ease, border-color 0.12s ease, filter 0.12s ease !important;
}}

.st-key-board_grid button:hover:not(:disabled) {{
    transform: translateY(-1px) !important;
    border-color: #ffd57e !important;
    color: #ffffff !important;
    filter: brightness(1.18) !important;
}}

.st-key-board_grid button:disabled {{
    opacity: 0.58 !important;
    cursor: not-allowed !important;
}}

/* Fired naval impact tiles */
.bs-tile {{
    height: 62px !important;
    min-height: 62px !important;
    max-height: 62px !important;
    border-radius: 9px;
    background: var(--bs-ocean);
    border: 1px solid var(--bs-ocean-border);
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
    box-sizing: border-box;
}}

.bs-tile.last-move {{
    box-shadow: 0 0 0 2px #ffffff, 0 4px 12px rgba(0, 0, 0, 0.4);
}}

.bs-crest {{
    width: 40px;
    height: 40px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 900;
    font-size: 1.25rem;
}}

.bs-crest.cap-hit {{
    background: radial-gradient(circle at 35% 30%, #ffd57e 0%, #d48920 65%, #7c4807 100%);
    color: #1f1100;
    border: 2px solid #fff0c2;
    box-shadow: 0 0 14px rgba(234, 179, 84, 0.7);
}}

.bs-crest.gen-hit {{
    background: radial-gradient(circle at 35% 30%, #ff998a 0%, #d93c2c 65%, #70150d 100%);
    color: #ffffff;
    border: 2px solid #ffd4cd;
    box-shadow: 0 0 14px rgba(239, 99, 81, 0.72);
}}

.bs-buoy {{
    width: 28px;
    height: 28px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 700;
    font-size: 0.92rem;
}}

.bs-buoy.cap-miss {{
    background: rgba(234, 179, 84, 0.16);
    border: 1.5px solid rgba(234, 179, 84, 0.65);
    color: #f6d38b;
}}

.bs-buoy.gen-miss {{
    background: rgba(239, 99, 81, 0.16);
    border: 1.5px solid rgba(239, 99, 81, 0.65);
    color: #ffb0a4;
}}

.bs-tile.sunk-cell {{
    background: rgba(130, 36, 28, 0.45);
    border-color: rgba(239, 99, 81, 0.7);
}}

.bs-tile-img {{
    width: 38px;
    height: 38px;
    object-fit: contain;
    background: #ffffff;
    border-radius: 6px;
    padding: 2px;
}}

/* Fleet radar rows */
.bs-fleet-list {{
    display: flex;
    flex-direction: column;
    gap: 0.42rem;
}}

.bs-fleet-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.42rem 0.65rem;
    border-radius: 9px;
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.1);
    font-size: 0.83rem;
    color: var(--bs-ink);
}}

.bs-fleet-row.sunk {{
    background: rgba(217, 60, 44, 0.16);
    border-color: rgba(239, 99, 81, 0.45);
    opacity: 0.82;
}}

.bs-ship-pips {{ display: inline-flex; gap: 4px; align-items: center; }}
.bs-pip {{ width: 11px; height: 11px; border-radius: 3px; background: var(--bs-accent); display: inline-block; }}
.bs-pip.sunk-cap {{ background: #eab354; }}
.bs-pip.sunk-gen {{ background: #ef6351; }}

/* Radio & wire log */
.bs-log-box {{
    background: rgba(0, 0, 0, 0.35);
    color: var(--bs-ink);
    border: 1px solid var(--bs-border);
    border-radius: 10px;
    padding: 0.65rem 0.75rem;
    max-height: 220px;
    overflow-y: auto;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75rem;
    line-height: 1.48;
}}

.bs-log-line {{ padding: 0.2rem 0; border-bottom: 1px solid rgba(255, 255, 255, 0.06); }}
.bs-log-line:last-child {{ border-bottom: none; }}
.bs-log-ts {{ color: var(--bs-ink-muted); margin-right: 0.4rem; }}
.bs-log-hit {{ color: #ffd57e; }}
.bs-log-sunk {{ color: #ff8c7a; font-weight: 700; }}
.bs-log-miss {{ color: #9ec1c7; }}
.bs-log-error {{ color: #f28b82; }}
.bs-log-gameover {{ color: #8ef0c0; font-weight: 700; }}
.bs-log-proto {{ display: block; color: var(--bs-ink-muted); font-size: 0.68rem; padding-left: 4.5rem; }}

.bs-room-code {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.75rem;
    font-weight: 800;
    letter-spacing: 0.28em;
    color: #ffd57e;
    background: rgba(0, 0, 0, 0.35);
    border: 2px dashed #eab354;
    border-radius: 12px;
    padding: 0.6rem 0.9rem;
    text-align: center;
    margin: 0.5rem 0;
}}

div[data-testid="stWidgetLabel"] label,
div[data-testid="stWidgetLabel"] p,
.stRadio label p,
.stToggle label p {{
    color: var(--bs-ink) !important;
    font-weight: 600 !important;
}}

button[kind="primary"] {{
    background: linear-gradient(180deg, #e7a742 0%, #bf7818 100%) !important;
    border-color: #ffd78d !important;
    color: #1c1000 !important;
    font-weight: 800 !important;
}}

button[kind="secondary"] {{
    background-color: var(--bs-surface-alt) !important;
    border-color: var(--bs-border) !important;
    color: var(--bs-ink) !important;
}}

button[kind="secondary"]:hover:not(:disabled) {{
    border-color: #ffffff !important;
}}
</style>
"""


# ==================== game/arcade_view.py ====================
THEME_CLASS_MAP = {
    "Ocean Teal": "sea-teal",
    "Rose Pink": "sea-pink",
    "Battleship Gray": "sea-gray",
}


def build_arcade_html(
    theme_name: str = "Ocean Teal",
    tile_style: str = "waves",
    music_enabled: bool = True,
    sfx_enabled: bool = True,
    show_log: bool = False,
    brand_icon_src: str = "",
) -> str:
    sea_class = THEME_CLASS_MAP.get(theme_name, "sea-teal")
    music_js = "true" if music_enabled else "false"
    sfx_js = "true" if sfx_enabled else "false"
    log_cls = "log-box show" if show_log else "log-box"
    brand_icon_html = (
        f'<img src="{brand_icon_src}" alt="Battleship icon" />'
        if brand_icon_src
        else "⚓"
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  * {{ box-sizing: border-box; }}
  body.sea-teal {{
    --ocean-a: #06212c; --ocean-b: #0c3949; --ocean-c: #155365;
    --sun-glint: rgba(152, 232, 245, 0.18);
    --hud-bg: rgba(9, 17, 22, 0.92); --hud-border: rgba(120, 206, 222, 0.28);
    --grid-line: rgba(190, 240, 250, 0.16); --marker: rgba(210, 244, 252, 0.54);
    --text-dim: #8db9c4;
  }}
  body.sea-pink {{
    --ocean-a: #24101c; --ocean-b: #3d1b2f; --ocean-c: #5e2a45;
    --sun-glint: rgba(255, 184, 206, 0.18);
    --hud-bg: rgba(24, 11, 18, 0.93); --hud-border: rgba(240, 152, 182, 0.30);
    --grid-line: rgba(255, 205, 222, 0.18); --marker: rgba(255, 214, 228, 0.54);
    --text-dim: #daa5b8;
  }}
  body.sea-gray {{
    --ocean-a: #161d24; --ocean-b: #24303b; --ocean-c: #364757;
    --sun-glint: rgba(208, 224, 240, 0.17);
    --hud-bg: rgba(15, 20, 25, 0.93); --hud-border: rgba(176, 196, 214, 0.28);
    --grid-line: rgba(215, 230, 245, 0.16); --marker: rgba(220, 232, 244, 0.52);
    --text-dim: #a2b4c5;
  }}

  html, body {{
    margin: 0; padding: 0; background: transparent; color: #f0f6f8;
    font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    user-select: none;
  }}

  .shell {{ max-width: 820px; margin: 0 auto; display: flex; flex-direction: column; gap: 10px; }}
  .hud {{
    background: var(--hud-bg); border: 1px solid var(--hud-border); border-radius: 14px;
    padding: 11px 14px; box-shadow: 0 12px 30px rgba(0,0,0,0.48), inset 0 1px 0 rgba(255,255,255,0.08);
  }}
  .hud-top {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 8px; padding-bottom: 9px; margin-bottom: 9px; border-bottom: 1px solid rgba(255,255,255,0.1);
  }}
  .brand {{ display: flex; align-items: center; gap: 9px; }}
  .brand-icon {{
    width: 34px; height: 34px; border-radius: 8px; overflow: hidden;
    background: linear-gradient(135deg, #f0b443, #a86512); color: #1b1000;
    border: 1px solid rgba(255, 224, 154, 0.65);
    font-size: 16px; font-weight: 900; display: flex; align-items: center; justify-content: center;
  }}
  .brand-icon img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .brand-title {{ font-size: 15px; font-weight: 900; letter-spacing: 0.12em; text-transform: uppercase; }}
  .brand-sub {{ font-size: 11px; color: var(--text-dim); }}

  .btn {{
    background: rgba(255,255,255,0.07); border: 1px solid var(--hud-border); color: #edf6f7;
    border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 700; cursor: pointer;
  }}
  .btn:hover {{ background: rgba(255,255,255,0.15); border-color: #ffffff; }}
  .btn.primary {{
    background: linear-gradient(180deg, #f0b443 0%, #c17b18 100%);
    border-color: #ffe09a; color: #1c1000; font-weight: 800;
  }}

  .score-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 9px; }}
  .p-card {{
    display: flex; align-items: center; justify-content: space-between;
    padding: 8px 12px; border-radius: 11px; border: 1px solid rgba(255,255,255,0.1);
    background: rgba(255,255,255,0.03); transition: all 0.2s ease;
  }}
  .p-card.cap-active {{
    border-color: #f0b443; background: linear-gradient(135deg, rgba(240,180,67,0.22), rgba(240,180,67,0.04));
    box-shadow: 0 0 20px rgba(240,180,67,0.24);
  }}
  .p-card.gen-active {{
    border-color: #f05a48; background: linear-gradient(135deg, rgba(240,90,72,0.22), rgba(240,90,72,0.04));
    box-shadow: 0 0 20px rgba(240,90,72,0.24);
  }}
  .p-info {{ display: flex; align-items: center; gap: 8px; }}
  .p-badge {{
    width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-weight: 900; font-size: 14px;
  }}
  .p-badge.cap {{ background: #f0b443; color: #1d1100; }}
  .p-badge.gen {{ background: #f05a48; color: #ffffff; }}
  .p-name {{ font-size: 12px; font-weight: 800; letter-spacing: 0.05em; text-transform: uppercase; }}
  .p-name.cap {{ color: #fcd34d; }}
  .p-name.gen {{ color: #fda4af; }}
  .p-meta {{ font-family: ui-monospace, Menlo, monospace; font-size: 11px; opacity: 0.75; }}
  .p-score {{ font-family: ui-monospace, Menlo, monospace; font-size: 28px; font-weight: 900; }}

  /* Top Hit & Miss Rules Strip */
  .rules-strip {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 8px; padding: 7px 11px; border-radius: 10px;
    background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08);
    font-size: 12px;
  }}
  .legend-group {{ display: flex; flex-wrap: wrap; align-items: center; gap: 11px; }}
  .mini {{
    display: inline-flex; width: 18px; height: 18px; border-radius: 50%;
    align-items: center; justify-content: center; font-size: 11px; font-weight: 900; margin-right: 4px;
  }}
  .turn-pill {{
    padding: 4px 11px; border-radius: 999px; font-size: 11px; font-weight: 900;
    letter-spacing: 0.06em; text-transform: uppercase;
  }}

  .arena {{
    position: relative; border-radius: 16px; padding: 13px 15px 12px 11px;
    background: linear-gradient(180deg, rgba(6,15,20,0.88), rgba(4,10,14,0.96));
    border: 2px solid var(--hud-border); box-shadow: 0 20px 46px rgba(0,0,0,0.62);
  }}
  .arena.shake {{ animation: shake 0.25s ease both; }}
  @keyframes shake {{ 15%,85%{{transform:translateX(-3px)}} 30%,70%{{transform:translateX(3px)}} 50%{{transform:translateX(-3px)}} }}

  .board-wrap {{
    display: grid; grid-template-columns: 22px 1fr; grid-template-rows: 18px 1fr;
    gap: 4px; max-width: 490px; margin: 0 auto;
  }}
  .col-axes {{
    grid-column: 2; display: grid; grid-template-columns: repeat(6, 1fr);
    text-align: center; font-family: ui-monospace, Menlo, monospace; font-size: 11px; font-weight: 800; color: var(--text-dim);
  }}
  .row-axes {{
    grid-row: 2; display: grid; grid-template-rows: repeat(6, 1fr);
    align-items: center; justify-items: center; font-family: ui-monospace, Menlo, monospace; font-size: 11px; font-weight: 800; color: var(--text-dim);
  }}

  .stage {{
    position: relative; width: 100%; aspect-ratio: 1/1; border-radius: 12px; overflow: hidden;
    border: 1.5px solid var(--hud-border); background: var(--ocean-a);
    box-shadow: inset 0 0 40px rgba(0,0,0,0.65);
  }}
  #ocean {{ position: absolute; inset: 0; width: 100%; height: 100%; z-index: 1; pointer-events: none; }}
  #shipLayer {{ position: absolute; inset: 0; z-index: 2; pointer-events: none; }}
  #grid {{ position: absolute; inset: 0; z-index: 3; display: grid; grid-template-columns: repeat(6, 1fr); grid-template-rows: repeat(6, 1fr); }}
  #fx {{ position: absolute; inset: 0; width: 100%; height: 100%; z-index: 4; pointer-events: none; }}

  .toast {{
    position: absolute; left: 50%; top: 12px; transform: translateX(-50%) translateY(-10px);
    z-index: 7; pointer-events: none; padding: 5px 14px; border-radius: 999px;
    font-size: 12px; font-weight: 800; white-space: nowrap; opacity: 0; transition: all 0.2s ease;
    box-shadow: 0 8px 20px rgba(0,0,0,0.55);
  }}
  .toast.show {{ opacity: 1; transform: translateX(-50%) translateY(0); }}

  .turn-splash {{
    position: absolute; left: 50%; top: 50%; transform: translate(-50%,-50%) scale(0.85);
    z-index: 8; pointer-events: none; padding: 9px 24px; border-radius: 12px;
    font-size: 20px; font-weight: 900; letter-spacing: 0.1em; text-transform: uppercase;
    white-space: nowrap; opacity: 0; transition: all 0.22s ease;
    box-shadow: 0 14px 36px rgba(0,0,0,0.65);
  }}
  .turn-splash.show {{ opacity: 1; transform: translate(-50%,-50%) scale(1); }}

  .cell {{
    position: relative; border: none; border-right: 1px solid var(--grid-line); border-bottom: 1px solid var(--grid-line);
    background: transparent; cursor: crosshair; display: flex; align-items: center; justify-content: center; padding: 0; outline: none;
  }}
  .cell:nth-child(6n) {{ border-right: none; }}
  .cell:nth-child(n+31) {{ border-bottom: none; }}
  .cell.open:hover:not(:disabled) {{ background: rgba(255,255,255,0.12); }}
  .cell.open:hover:not(:disabled) .aim {{ opacity: 1; transform: scale(1); }}
  .cell.open:hover:not(:disabled) .wmark {{ opacity: 0; }}

  .wmark {{ pointer-events: none; transition: opacity 0.12s ease; color: var(--marker); filter: drop-shadow(0 1px 3px rgba(0,0,0,0.55)); }}
  .wdot {{ width: 9px; height: 9px; border-radius: 50%; background: var(--marker); box-shadow: 0 0 8px rgba(0,0,0,0.45); }}
  .wcoord {{ font-family: ui-monospace, Menlo, monospace; font-size: 12px; font-weight: 800; color: var(--marker); text-shadow: 0 1px 3px rgba(0,0,0,0.7); }}

  .aim {{
    position: absolute; width: 42px; height: 42px; pointer-events: none;
    opacity: 0; transform: scale(1.18); transition: all 0.12s ease;
    filter: drop-shadow(0 2px 6px rgba(0,0,0,0.75));
  }}

  .hit {{
    width: 42px; height: 42px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-weight: 900; font-size: 19px; animation: pop 0.26s cubic-bezier(0.22,1.4,0.36,1) both;
  }}
  .hit.cap {{ background: radial-gradient(circle at 35% 30%, #ffe28f 0%, #d88d1d 60%, #744105 100%); color: #1c0f00; border: 2px solid #fff3c9; box-shadow: 0 0 20px rgba(240,180,67,0.82); }}
  .hit.gen {{ background: radial-gradient(circle at 35% 30%, #ffa396 0%, #dc3a2a 60%, #6d120a 100%); color: #ffffff; border: 2px solid #ffd8d1; box-shadow: 0 0 20px rgba(240,90,72,0.82); }}
  .miss {{
    width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-family: ui-monospace, Menlo, monospace; font-weight: 800; font-size: 13px;
  }}
  .miss.cap {{ background: rgba(15,36,44,0.62); border: 2px solid rgba(240,180,67,0.82); color: #ffe09a; }}
  .miss.gen {{ background: rgba(34,18,22,0.62); border: 2px solid rgba(240,90,72,0.82); color: #ffc2b8; }}
  .last-ring {{ position: absolute; inset: 4px; border-radius: 8px; border: 2px solid rgba(255,255,255,0.85); pointer-events: none; }}
  @keyframes pop {{ 0%{{transform:scale(0.3);opacity:0}} 100%{{transform:scale(1);opacity:1}} }}

  .ship-hull {{ position: absolute; display: flex; align-items: center; justify-content: center; padding: 4px; filter: drop-shadow(0 6px 10px rgba(0,0,0,0.72)); animation: reveal 0.4s ease-out both; }}
  @keyframes reveal {{ from{{opacity:0;transform:scale(0.9)}} to{{opacity:1;transform:scale(1)}} }}

  .foot-strip {{
    margin-top: 9px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.1);
    display: flex; justify-content: space-between; align-items: center; font-family: ui-monospace, Menlo, monospace; font-size: 11px; color: var(--text-dim);
  }}

  .fleet-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 8px; }}
  .fleet-chip {{ background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.11); border-radius: 10px; padding: 7px 9px; display: flex; flex-direction: column; gap: 4px; }}
  .fleet-chip.sunk {{ background: rgba(220,58,42,0.18); border-color: rgba(240,90,72,0.5); }}
  .fleet-meta {{ display: flex; justify-content: space-between; align-items: center; font-size: 11px; }}

  .overlay {{
    position: absolute; inset: 0; z-index: 12; background: rgba(5,13,18,0.82); backdrop-filter: blur(4px);
    display: none; align-items: center; justify-content: center; padding: 16px;
  }}
  .overlay.show {{ display: flex; }}
  .overlay-box {{ background: var(--hud-bg); border: 1px solid var(--hud-border); border-radius: 14px; padding: 22px; max-width: 320px; width: 100%; text-align: center; }}

  .log-box {{ display: none; font-family: ui-monospace, Menlo, monospace; font-size: 11px; max-height: 130px; overflow-y: auto; margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.1); }}
  .log-box.show {{ display: block; }}

  @media (max-width: 640px) {{
    .score-row {{ grid-template-columns: 1fr; }}
    .fleet-grid {{ grid-template-columns: repeat(2, 1fr); }}
  }}
</style>
</head>
<body class="{sea_class}">
<div class="shell">
  <div class="hud">
    <div class="hud-top">
      <div class="brand">
        <div class="brand-icon">{brand_icon_html}</div>
        <div>
          <div class="brand-title">BATTLESHIP</div>
          <div class="brand-sub">One shared sea · 4 hidden ships · Most hits wins</div>
        </div>
      </div>
      <button id="newBtn" class="btn primary">New Battle</button>
    </div>

    <div class="score-row">
      <div id="capCard" class="p-card cap-active">
        <div class="p-info">
          <div class="p-badge cap">C</div>
          <div>
            <div class="p-name cap">Captain</div>
            <div id="capMeta" class="p-meta">0/0 hits · 0 wins</div>
          </div>
        </div>
        <div id="capScore" class="p-score">0</div>
      </div>
      <div id="genCard" class="p-card">
        <div id="genScore" class="p-score">0</div>
        <div class="p-info">
          <div style="text-align:right">
            <div class="p-name gen">General</div>
            <div id="genMeta" class="p-meta">0/0 hits · 0 wins</div>
          </div>
          <div class="p-badge gen">G</div>
        </div>
      </div>
    </div>

    <div class="rules-strip">
      <div class="legend-group">
        <span style="color:#fde68a;font-weight:700"><span class="mini" style="background:#f0b443;color:#1d1100">C</span>Hit +1</span>
        <span style="color:#fecdd3;font-weight:700"><span class="mini" style="background:#f05a48;color:#fff">G</span>Hit +1</span>
        <span style="opacity:0.85">c / g = Miss (0)</span>
      </div>
      <div style="display:flex;align-items:center;gap:8px">
        <span id="turnPill" class="turn-pill" style="background:rgba(240,180,67,0.22);color:#ffe09a;border:1px solid rgba(240,180,67,0.55)">Captain's Turn · Fire!</span>
        <span id="remTag" style="font-family:ui-monospace,Menlo,monospace;font-size:11px;color:var(--text-dim)">10 left</span>
      </div>
    </div>
  </div>

  <div id="arena" class="arena">
    <div class="board-wrap">
      <div class="col-axes"><span>A</span><span>B</span><span>C</span><span>D</span><span>E</span><span>F</span></div>
      <div class="row-axes"><span>1</span><span>2</span><span>3</span><span>4</span><span>5</span><span>6</span></div>
      <div class="stage">
        <canvas id="ocean"></canvas>
        <div id="shipLayer"></div>
        <div id="grid"></div>
        <canvas id="fx"></canvas>
        <div id="toast" class="toast"></div>
        <div id="turnSplash" class="turn-splash">CAPTAIN'S TURN!</div>
        <div id="overlay" class="overlay">
          <div class="overlay-box">
            <div id="winIcon" style="font-size:34px">🏆</div>
            <div id="winTitle" style="font-size:19px;font-weight:900;margin-top:6px;letter-spacing:0.06em">CAPTAIN WINS!</div>
            <div id="winSub" style="font-family:ui-monospace,Menlo,monospace;font-size:12px;color:var(--text-dim);margin:6px 0 14px"></div>
            <div style="display:flex;gap:8px;justify-content:center">
              <button id="againBtn" class="btn primary">Play Again</button>
              <button id="inspectBtn" class="btn">Inspect Sea</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="foot-strip">
      <span id="musicHint">🎵 Click any ocean tile to fire &amp; start soundtrack</span>
      <span id="aimTag" style="padding:2px 8px;border-radius:6px;background:rgba(255,255,255,0.06);border:1px solid rgba(255,255,255,0.12);color:#edf6f7">AIM: --</span>
    </div>
  </div>

  <div class="hud">
    <div style="display:flex;justify-content:space-between;font-size:11px;font-weight:800;letter-spacing:0.09em;color:var(--text-dim)">
      <span>HIDDEN SHIPS IN THESE WATERS</span>
      <span id="fleetCount" style="font-family:ui-monospace,Menlo,monospace;color:#edf6f7">4 VESSELS AFLOAT</span>
    </div>
    <div id="fleetGrid" class="fleet-grid"></div>
    <div id="logBox" class="{log_cls}"></div>
  </div>
</div>

<script>
  const COLS=['A','B','C','D','E','F'];
  const TILE_STYLE='{tile_style}';
  const musicOn={music_js};
  const sfxOn={sfx_js};
  let audioCtx=null, musicStarted=false, musicStep=0, toastTimer=null, splashTimer=null;
  function secLabel(r,c) {{ return COLS[c]+(r+1); }}

  function ensureAudio() {{
    if (!audioCtx) {{ const C=window.AudioContext||window.webkitAudioContext; if (C) audioCtx=new C(); }}
    if (audioCtx && audioCtx.state==='suspended') audioCtx.resume();
    return audioCtx;
  }}
  function startMusic() {{
    if (!musicOn || musicStarted) return;
    const ctx=ensureAudio(); if (!ctx) return;
    musicStarted=true;
    document.getElementById('musicHint').textContent='🎵 Naval soundtrack playing · Adjust in Settings';
    const bass=[73.42,73.42,87.31,73.42,65.41,65.41,82.41,98.00], pads=[293.66,349.23,440.00,329.63];
    setInterval(()=>{{
      if (!musicOn || !audioCtx || audioCtx.state!=='running') return;
      const now=audioCtx.currentTime, st=musicStep%8;
      const b=audioCtx.createOscillator(), bf=audioCtx.createBiquadFilter(), bg=audioCtx.createGain();
      b.type='sawtooth'; b.frequency.setValueAtTime(bass[st],now); bf.type='lowpass'; bf.frequency.setValueAtTime(260,now);
      bg.gain.setValueAtTime(0.052,now); bg.gain.exponentialRampToValueAtTime(0.001,now+0.34);
      b.connect(bf).connect(bg).connect(audioCtx.destination); b.start(now); b.stop(now+0.36);
      if (st%4===0) {{
        const p=audioCtx.createOscillator(), pg=audioCtx.createGain();
        p.type='triangle'; p.frequency.setValueAtTime(pads[Math.floor(musicStep/4)%pads.length],now);
        pg.gain.setValueAtTime(0.001,now); pg.gain.linearRampToValueAtTime(0.026,now+0.25); pg.gain.exponentialRampToValueAtTime(0.001,now+1.45);
        p.connect(pg).connect(audioCtx.destination); p.start(now); p.stop(now+1.5);
      }}
      if (st===6) {{
        const png=audioCtx.createOscillator(), g=audioCtx.createGain();
        png.type='sine'; png.frequency.setValueAtTime(1174.66,now); g.gain.setValueAtTime(0.014,now); g.gain.exponentialRampToValueAtTime(0.0005,now+0.44);
        png.connect(g).connect(audioCtx.destination); png.start(now); png.stop(now+0.46);
      }}
      musicStep++;
    }}, 390);
  }}
  function playSplash() {{
    if (!sfxOn) return; const ctx=ensureAudio(); if (!ctx) return;
    const now=ctx.currentTime, buf=ctx.createBuffer(1,Math.floor(ctx.sampleRate*0.26),ctx.sampleRate), d=buf.getChannelData(0);
    for (let i=0;i<d.length;i++) d[i]=(Math.random()*2-1)*Math.exp(-i/(ctx.sampleRate*0.08));
    const n=ctx.createBufferSource(); n.buffer=buf;
    const f=ctx.createBiquadFilter(); f.type='bandpass'; f.frequency.setValueAtTime(840,now);
    const g=ctx.createGain(); g.gain.setValueAtTime(0.28,now); g.gain.exponentialRampToValueAtTime(0.001,now+0.26);
    n.connect(f).connect(g).connect(ctx.destination); n.start(now);
  }}
  function playBoom(sunk) {{
    if (!sfxOn) return; const ctx=ensureAudio(); if (!ctx) return;
    const now=ctx.currentTime, dur=sunk?0.68:0.4;
    const o=ctx.createOscillator(), g=ctx.createGain();
    o.type='sawtooth'; o.frequency.setValueAtTime(150,now); o.frequency.exponentialRampToValueAtTime(28,now+dur);
    g.gain.setValueAtTime(0.32,now); g.gain.exponentialRampToValueAtTime(0.001,now+dur);
    o.connect(g).connect(ctx.destination); o.start(now); o.stop(now+dur);
  }}
  function playFanfare() {{
    if (!sfxOn) return; const ctx=ensureAudio(); if (!ctx) return;
    [392,523.25,659.25,783.99].forEach((f,i)=>{{
      const t=ctx.currentTime+i*0.11, o=ctx.createOscillator(), g=ctx.createGain();
      o.type='triangle'; o.frequency.setValueAtTime(f,t); g.gain.setValueAtTime(0.18,t); g.gain.exponentialRampToValueAtTime(0.001,t+0.34);
      o.connect(g).connect(ctx.destination); o.start(t); o.stop(t+0.36);
    }});
  }}

  const WAVE_SVG=`<svg class="wmark" width="28" height="14" viewBox="0 0 28 14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M2 5 Q6 1 10 5 T18 5 T26 5"/><path d="M5 10 Q9 6 13 10 T21 10" opacity="0.72"/></svg>`;
  const AIM_SVG=`<svg class="aim" viewBox="0 0 44 44" fill="none" stroke="#ffe599" stroke-width="2.2" stroke-linecap="round"><circle cx="22" cy="22" r="12"/><circle cx="22" cy="22" r="2.2" fill="#ffe599" stroke="none"/><line x1="22" y1="3" x2="22" y2="11"/><line x1="22" y1="33" x2="22" y2="41"/><line x1="3" y1="22" x2="11" y2="22"/><line x1="33" y1="22" x2="41" y2="22"/></svg>`;

  function shipSvg(len, vertical, sunk) {{
    const a=sunk?'#4a2d29':'#637885', b=sunk?'#2c1917':'#3a4b56', dk=sunk?'#251513':'#26343d', tr=sunk?'#f08270':'#bfd3df', w=len*60, h=44;
    let t='';
    if (len===4) t=`<rect x="40" y="13" width="26" height="18" rx="4" fill="${{dk}}" stroke="${{tr}}"/><line x1="66" y1="18" x2="88" y2="18" stroke="${{tr}}" stroke-width="2.5"/><line x1="66" y1="26" x2="88" y2="26" stroke="${{tr}}" stroke-width="2.5"/><rect x="96" y="9" width="46" height="26" rx="5" fill="${{dk}}" stroke="${{tr}}"/><rect x="158" y="13" width="26" height="18" rx="4" fill="${{dk}}" stroke="${{tr}}"/><line x1="184" y1="18" x2="206" y2="18" stroke="${{tr}}" stroke-width="2.5"/><line x1="184" y1="26" x2="206" y2="26" stroke="${{tr}}" stroke-width="2.5"/>`;
    else if (len===3) t=`<rect x="34" y="14" width="22" height="16" rx="4" fill="${{dk}}" stroke="${{tr}}"/><line x1="56" y1="22" x2="74" y2="22" stroke="${{tr}}" stroke-width="3"/><rect x="78" y="10" width="38" height="24" rx="5" fill="${{dk}}" stroke="${{tr}}"/>`;
    else if (len===2) t=`<rect x="26" y="14" width="26" height="16" rx="4" fill="${{dk}}" stroke="${{tr}}"/><line x1="52" y1="22" x2="70" y2="22" stroke="${{tr}}" stroke-width="2.5"/>`;
    else t=`<ellipse cx="30" cy="22" rx="11" ry="7" fill="${{dk}}" stroke="${{tr}}"/><circle cx="30" cy="22" r="3" fill="${{tr}}"/>`;
    const body=len===1?`<ellipse cx="30" cy="22" rx="22" ry="13" fill="${{a}}" stroke="${{tr}}" stroke-width="1.8"/>`:`<path d="M 10 10 L ${{w-30}} 6 Q ${{w-4}} 22 ${{w-30}} 38 L 10 34 Q 4 22 10 10 Z" fill="${{a}}" stroke="${{tr}}" stroke-width="1.8"/>`;
    const rot=vertical?'transform:rotate(90deg);':'';
    return `<svg viewBox="0 0 ${{w}} ${{h}}" preserveAspectRatio="xMidYMid meet" style="${{rot}}width:100%;height:100%">${{body}}${{t}}</svg>`;
  }}

  const oc=document.getElementById('ocean'), octx=oc.getContext('2d');
  const fx=document.getElementById('fx'), fctx=fx.getContext('2d');
  let parts=[], rips=[], wt=0;
  function syncSize() {{
    const st=document.querySelector('.stage');
    oc.width=st.clientWidth; oc.height=st.clientHeight;
    fx.width=st.clientWidth; fx.height=st.clientHeight;
  }}
  window.addEventListener('resize', syncSize);
  function burst(r,c,hit,sunk,role) {{
    const cw=fx.width/6, ch=fx.height/6, cx=(c+0.5)*cw, cy=(r+0.5)*ch;
    if (hit) {{
      const cols=role==='C'?['#fff7cc','#ffb703','#fb8500']:['#ffe0db','#ff5946','#d62828'];
      for (let i=0;i<(sunk?34:20);i++) {{
        const a=Math.random()*Math.PI*2, sp=1+Math.random()*(sunk?4.5:3);
        parts.push({{x:cx,y:cy,vx:Math.cos(a)*sp,vy:Math.sin(a)*sp,life:1,d:0.023,sz:2.5+Math.random()*4,col:cols[i%cols.length]}});
      }}
      rips.push({{x:cx,y:cy,rad:6,max:sunk?cw*1.4:cw*0.9,a:0.95,col:'#ffd580',w:3}});
    }} else {{
      for (let i=0;i<12;i++) {{
        const a=Math.random()*Math.PI*2, sp=0.8+Math.random()*2;
        parts.push({{x:cx,y:cy,vx:Math.cos(a)*sp,vy:Math.sin(a)*sp,life:1,d:0.032,sz:2.3,col:'#daf7ff'}});
      }}
      rips.push({{x:cx,y:cy,rad:4,max:cw*0.7,a:0.85,col:'#ccf4ff',w:2.2}});
    }}
  }}
  function loop() {{
    wt+=0.018;
    const w=oc.width, h=oc.height;
    if (w>0 && h>0) {{
      const cs=getComputedStyle(document.body);
      const grad=octx.createRadialGradient(w*0.42,h*0.32,w*0.05,w*0.5,h*0.5,w*0.78);
      grad.addColorStop(0,cs.getPropertyValue('--ocean-c').trim());
      grad.addColorStop(0.55,cs.getPropertyValue('--ocean-b').trim());
      grad.addColorStop(1,cs.getPropertyValue('--ocean-a').trim());
      octx.fillStyle=grad; octx.fillRect(0,0,w,h);
      const glint=cs.getPropertyValue('--sun-glint').trim();
      for (let b=0;b<14;b++) {{
        const by=(b/13)*h; octx.beginPath();
        for (let x=0;x<=w;x+=18) {{
          const dy=Math.sin(x*0.02+wt*1.2+b*0.9)*6+Math.cos(x*0.012-wt*0.8+b)*4;
          if (x===0) octx.moveTo(x,by+dy); else octx.lineTo(x,by+dy);
        }}
        octx.strokeStyle=b%3===0?glint:'rgba(255,255,255,0.055)'; octx.lineWidth=b%3===0?2.2:1.2; octx.stroke();
      }}
    }}
    if (game && Math.random()<0.35) {{
      const cw=fx.width/6, ch=fx.height/6;
      for (let r=0;r<6;r++) for (let c=0;c<6;c++) if (game.board[r][c].hit && Math.random()<0.15) {{
        parts.push({{x:(c+0.5)*cw+(Math.random()-0.5)*14,y:(r+0.45)*ch,vx:(Math.random()-0.5)*0.4,vy:-0.55-Math.random()*0.6,life:0.7,d:0.014,sz:3+Math.random()*3.8,col:Math.random()<0.35?'#ff9f43':'rgba(30,36,42,0.75)'}});
      }}
    }}
    fctx.clearRect(0,0,fx.width,fx.height);
    rips=rips.filter(r=>r.a>0.02);
    for (const r of rips) {{ r.rad+=(r.max-r.rad)*0.14+0.8; r.a*=0.91; fctx.beginPath(); fctx.arc(r.x,r.y,r.rad,0,Math.PI*2); fctx.strokeStyle=r.col; fctx.globalAlpha=r.a; fctx.lineWidth=r.w; fctx.stroke(); }}
    parts=parts.filter(p=>p.life>0.02);
    for (const p of parts) {{ p.x+=p.vx; p.y+=p.vy; p.vx*=0.95; p.vy*=0.96; p.life-=p.d; fctx.globalAlpha=Math.max(0,p.life); fctx.fillStyle=p.col; fctx.beginPath(); fctx.arc(p.x,p.y,Math.max(0.8,p.sz*p.life),0,Math.PI*2); fctx.fill(); }}
    fctx.globalAlpha=1;
    requestAnimationFrame(loop);
  }}

  function showToast(msg, kind) {{
    const el=document.getElementById('toast'); el.textContent=msg;
    if (kind==='sunk') {{ el.style.background='#c83e31'; el.style.color='#fff'; el.style.border='1px solid #ffb0a4'; }}
    else if (kind==='hit') {{ el.style.background='#d88d1d'; el.style.color='#1b1000'; el.style.border='1px solid #fff0c2'; }}
    else {{ el.style.background='rgba(10,32,40,0.94)'; el.style.color='#d5f7ff'; el.style.border='1px solid rgba(180,240,255,0.48)'; }}
    el.classList.add('show'); clearTimeout(toastTimer); toastTimer=setTimeout(()=>el.classList.remove('show'),1400);
  }}
  function flashTurn(role) {{
    const el=document.getElementById('turnSplash');
    el.textContent=role==='C'?"CAPTAIN'S TURN!":"GENERAL'S TURN!";
    if (role==='C') {{ el.style.background='linear-gradient(135deg,rgba(240,180,67,0.95),rgba(180,104,12,0.95))'; el.style.color='#1b1000'; el.style.border='2px solid #fff3c9'; }}
    else {{ el.style.background='linear-gradient(135deg,rgba(240,90,72,0.95),rgba(168,30,20,0.95))'; el.style.color='#fff'; el.style.border='2px solid #ffd5ce'; }}
    el.classList.add('show'); clearTimeout(splashTimer); splashTimer=setTimeout(()=>el.classList.remove('show'),900);
  }}

  const SPECS=[{{id:'battleship',name:'Battleship',length:4}},{{id:'cruiser',name:'Cruiser',length:3}},{{id:'destroyer',name:'Destroyer',length:2}},{{id:'submarine',name:'Submarine',length:1}}];
  let roundNum=1, wins={{C:0,G:0}}, game=null;
  function rName(r) {{ return r==='C'?'Captain':'General'; }}
  function placeFleet() {{
    for (let t=0;t<200;t++) {{
      const used=new Set(), out=[]; let ok=true;
      for (const s of SPECS) {{
        const cands=[];
        for (let r=0;r<6;r++) for (let c=0;c<6;c++) {{
          if (c+s.length<=6) {{ const cs=Array.from({{length:s.length}},(_,k)=>[r,c+k]); if (cs.every(([rr,cc])=>!used.has(rr+','+cc))) cands.push({{cs,v:false}}); }}
          if (s.length>1 && r+s.length<=6) {{ const cs=Array.from({{length:s.length}},(_,k)=>[r+k,c]); if (cs.every(([rr,cc])=>!used.has(rr+','+cc))) cands.push({{cs,v:true}}); }}
        }}
        if (!cands.length) {{ ok=false; break; }}
        const p=cands[Math.floor(Math.random()*cands.length)]; p.cs.forEach(([rr,cc])=>used.add(rr+','+cc));
        out.push({{...s,cells:p.cs,vertical:p.v,hits:0,sunk:false,sunkBy:null}});
      }}
      if (ok) return out;
    }}
  }}
  function makeGame(starter='C') {{
    const ships=placeFleet(), m=new Map();
    ships.forEach(s=>s.cells.forEach(([r,c])=>m.set(r+','+c,s.id)));
    const board=Array.from({{length:6}},(_,r)=>Array.from({{length:6}},(_,c)=>({{r,c,by:null,hit:false,sid:m.get(r+','+c)||null}})));
    return {{ships,board,turn:starter,scores:{{C:0,G:0}},shots:{{C:0,G:0}},hits:{{C:0,G:0}},moves:0,last:null,over:false,winner:null,logs:[`new game,${{starter}}`]}};
  }}
  function openMark(r,c) {{
    if (TILE_STYLE==='waves') return WAVE_SVG;
    if (TILE_STYLE==='dots') return '<span class="wmark wdot"></span>';
    return `<span class="wmark wcoord">${{secLabel(r,c)}}</span>`;
  }}

  function fire(r,c) {{
    startMusic();
    if (game.over) return;
    const cell=game.board[r][c]; if (cell.by) return;
    const role=game.turn, sec=secLabel(r,c);
    cell.by=role; game.shots[role]++; game.moves++; game.last=r+','+c;
    let sunkShip=null;
    if (cell.sid) {{
      cell.hit=true; game.scores[role]++; game.hits[role]++;
      const s=game.ships.find(x=>x.id===cell.sid); s.hits++;
      if (s.hits>=s.length) {{ s.sunk=true; s.sunkBy=role; sunkShip=s; }}
    }}
    if (cell.hit) {{
      const ar=document.getElementById('arena'); ar.classList.remove('shake'); void ar.offsetWidth; ar.classList.add('shake');
      playBoom(Boolean(sunkShip));
      if (sunkShip) {{ sunkShip.cells.forEach(([sr,sc],i)=>setTimeout(()=>burst(sr,sc,true,true,role),i*70)); showToast(`💥 ${{sunkShip.name.toUpperCase()}} SUNK!`,'sunk'); }}
      else {{ burst(r,c,true,false,role); showToast(`🔥 DIRECT HIT at ${{sec}}! +1`,'hit'); }}
    }} else {{ playSplash(); burst(r,c,false,false,role); showToast(`💦 SPLASH at ${{sec}} — Miss`,'miss'); }}
    game.logs.push(`valid move,${{role}},${{r}},${{c}},${{game.scores.C}},${{game.scores.G}}`);

    if (game.ships.every(s=>s.sunk) || game.moves>=36) {{
      game.over=true; playFanfare();
      if (game.scores.C>game.scores.G) {{ game.winner='C'; wins.C++; game.logs.push('game over,C'); }}
      else if (game.scores.G>game.scores.C) {{ game.winner='G'; wins.G++; game.logs.push('game over,G'); }}
      else {{ game.winner='TIE'; game.logs.push('game over,tie'); }}
      render(true);
    }} else {{ game.turn=role==='C'?'G':'C'; render(false); flashTurn(game.turn); }}
  }}

  function render(showWin=false) {{
    document.getElementById('capScore').textContent=game.scores.C;
    document.getElementById('genScore').textContent=game.scores.G;
    document.getElementById('capMeta').textContent=`${{game.hits.C}}/${{game.shots.C}} hits · ${{wins.C}} wins`;
    document.getElementById('genMeta').textContent=`${{game.hits.G}}/${{game.shots.G}} hits · ${{wins.G}} wins`;
    document.getElementById('capCard').classList.toggle('cap-active', !game.over && game.turn==='C');
    document.getElementById('genCard').classList.toggle('gen-active', !game.over && game.turn==='G');

    const rem=10-(game.scores.C+game.scores.G);
    document.getElementById('remTag').textContent=`${{rem}} left`;
    const pill=document.getElementById('turnPill');
    if (game.over) {{
      pill.textContent=game.winner==='TIE'?'Draw!':`${{rName(game.winner)}} Wins!`;
      pill.style.background='rgba(110,231,183,0.22)'; pill.style.color='#8ef0c0'; pill.style.border='1px solid rgba(110,231,183,0.55)';
    }} else if (game.turn==='C') {{
      pill.textContent="Captain's Turn · Fire!";
      pill.style.background='rgba(240,180,67,0.22)'; pill.style.color='#ffe09a'; pill.style.border='1px solid rgba(240,180,67,0.55)';
    }} else {{
      pill.textContent="General's Turn · Fire!";
      pill.style.background='rgba(240,90,72,0.24)'; pill.style.color='#ffc2b8'; pill.style.border='1px solid rgba(240,90,72,0.55)';
    }}

    const sl=document.getElementById('shipLayer'); sl.innerHTML='';
    for (const s of game.ships) {{
      if (!s.sunk && !game.over) continue;
      const minR=Math.min(...s.cells.map(x=>x[0])), minC=Math.min(...s.cells.map(x=>x[1]));
      const d=document.createElement('div'); d.className='ship-hull';
      d.style.left=(minC/6)*100+'%'; d.style.top=(minR/6)*100+'%';
      d.style.width=((s.vertical?1:s.length)/6)*100+'%'; d.style.height=((s.vertical?s.length:1)/6)*100+'%';
      d.innerHTML=shipSvg(s.length,s.vertical,s.sunk); sl.appendChild(d);
    }}

    const g=document.getElementById('grid'); g.innerHTML='';
    for (let r=0;r<6;r++) for (let c=0;c<6;c++) {{
      const cell=game.board[r][c], b=document.createElement('button'), isLast=game.last===r+','+c;
      if (cell.by) {{
        b.className='cell'; b.disabled=true;
        const cls=cell.by==='C'?'cap':'gen';
        b.innerHTML=(cell.hit?`<div class="hit ${{cls}}">${{cell.by}}</div>`:`<div class="miss ${{cls}}">${{cell.by.toLowerCase()}}</div>`)+(isLast?'<div class="last-ring"></div>':'');
      }} else {{
        b.className='cell open'; b.disabled=game.over;
        b.innerHTML=openMark(r,c)+AIM_SVG;
        b.onmouseenter=()=>document.getElementById('aimTag').textContent=`AIM: ${{secLabel(r,c)}}`;
        b.onmouseleave=()=>document.getElementById('aimTag').textContent='AIM: --';
        b.onclick=()=>fire(r,c);
      }}
      g.appendChild(b);
    }}

    const afloat=game.ships.filter(s=>!s.sunk).length;
    document.getElementById('fleetCount').textContent=`${{afloat}} VESSEL${{afloat===1?'':'S'}} AFLOAT`;
    const fg=document.getElementById('fleetGrid'); fg.innerHTML='';
    for (const s of game.ships) {{
      const ch=document.createElement('div'); ch.className='fleet-chip'+(s.sunk?' sunk':'');
      const st=s.sunk?`<span style="color:${{s.sunkBy==='C'?'#fcd34d':'#fda4af'}};font-weight:800">SUNK · ${{s.sunkBy}}</span>`:`<span style="opacity:0.7">${{s.length}} ${{s.length===1?'part':'parts'}}</span>`;
      ch.innerHTML=`<div style="height:26px">${{shipSvg(s.length,false,s.sunk)}}</div><div class="fleet-meta"><strong>${{s.name}}</strong>${{st}}</div>`;
      fg.appendChild(ch);
    }}

    document.getElementById('logBox').innerHTML=[...game.logs].reverse().map(x=>`<div style="padding:2px 0;border-bottom:1px solid rgba(255,255,255,0.08)">↳ ${{x}}</div>`).join('');

    if (showWin && game.over) {{
      document.getElementById('winIcon').textContent=game.winner==='TIE'?'⚓':'🏆';
      document.getElementById('winTitle').textContent=game.winner==='TIE'?'NAVAL DRAW!':`${{rName(game.winner).toUpperCase()}} (${{game.winner}}) WINS!`;
      document.getElementById('winSub').textContent=`Captain ${{game.scores.C}} — ${{game.scores.G}} General · Round ${{roundNum}}`;
      document.getElementById('overlay').classList.add('show');
    }}
  }}

  function fresh() {{ roundNum++; document.getElementById('overlay').classList.remove('show'); game=makeGame(roundNum%2===0?'G':'C'); render(false); flashTurn(game.turn); }}
  document.getElementById('newBtn').onclick=fresh;
  document.getElementById('againBtn').onclick=fresh;
  document.getElementById('inspectBtn').onclick=()=>document.getElementById('overlay').classList.remove('show');

  game=makeGame('C'); render(false); syncSize(); requestAnimationFrame(loop);
</script>
</body>
</html>"""


# ==================== app.py ====================
ASSETS_DIR = Path(__file__).parent / "assets"
APP_ICON_PATH = ASSETS_DIR / "app_icon.png"
_PAGE_ICON = (
    str(APP_ICON_PATH)
    if APP_ICON_PATH.exists()
    else (str(ASSETS_DIR / "battleship.jpg") if (ASSETS_DIR / "battleship.jpg").exists() else "⚓")
)

st.set_page_config(
    page_title="Battleship — Captain vs. General",
    page_icon=_PAGE_ICON,
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_resource
def get_room_manager() -> RoomManager:
    """Shared in-memory multiplayer room registry across all connected sessions."""
    return RoomManager()


@st.cache_data
def load_encoded_assets() -> Dict[str, str]:
    """Load and base64-encode the original 2023 artwork once."""
    files = {
        "icon": ("app_icon.png", "image/png"),
        "banner": ("battleship.jpg", "image/jpeg"),
        "C": ("c_upper.png", "image/png"),
        "c": ("c_lower.png", "image/png"),
        "G": ("g_upper.png", "image/png"),
        "g": ("g_lower.png", "image/png"),
    }
    encoded: Dict[str, str] = {}
    for key, (filename, mime) in files.items():
        path = ASSETS_DIR / filename
        if path.exists():
            raw = base64.b64encode(path.read_bytes()).decode("ascii")
            encoded[key] = f"data:{mime};base64,{raw}"
    return encoded


def init_session_state() -> None:
    defaults = {
        "mode": "Local 2-Player (Same Screen)",
        "theme": THEME_OPTIONS[0],
        "tile_style": "waves",
        "music_enabled": True,
        "sfx_enabled": True,
        "classic_icons": False,
        "show_protocol": False,
        # Local 2-player state
        "local_game": BattleshipGame(starting_role="C"),
        "local_cap_name": "Captain",
        "local_gen_name": "General",
        "local_wins": {"C": 0, "G": 0},
        "local_ties": 0,
        "local_round": 1,
        "local_counted_game_id": None,
        "local_exited": False,
        # Online 2-player state
        "player_name": "",
        "room_code": None,
        "my_role": None,
        "join_code_input": "",
        "room_error": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    # Auto-detect shared ?room=XXXX invite parameter
    room_param = st.query_params.get("room")
    if room_param and not st.session_state["room_code"] and not st.session_state["join_code_input"]:
        st.session_state["mode"] = "Online 2-Player Room"
        st.session_state["join_code_input"] = str(room_param).strip().upper()[:6]


@st.dialog("Battleship Field Manual")
def show_manual_dialog() -> None:
    assets = load_encoded_assets()
    if "banner" in assets:
        st.markdown(
            f'<img src="{assets["banner"]}" style="width:100%;border-radius:10px;margin-bottom:0.75rem;" alt="Battleship 2023 Banner" />',
            unsafe_allow_html=True,
        )

    st.markdown(
        """
### Original 2023 Rules — Captain (`C`) vs. General (`G`)

1. **Shared 6×6 Sea (`0–5, 0–5`):** Both players hunt the same hidden fleet on a shared 6×6 grid.
2. **Hidden Fleet (10 total segments):**
   - **Battleship** — 4 cells
   - **Cruiser** — 3 cells
   - **Destroyer** — 2 cells
   - **Submarine** — 1 cell
3. **Turn-by-Turn Fire:** **Captain (`C`)** and **General (`G`)** take turns selecting any untargeted coordinate `(row, col)`.
4. **Scoring & Markers:**
   - **Hit (+1 point):** Marked with uppercase **`C`** (Captain) or **`G`** (General).
   - **Miss (0 points):** Marked with lowercase **`c`** (Captain) or **`g`** (General).
   - Toggle **2023 Icons** to display the original `c_upper.png`, `c_lower.png`, `g_upper.png`, and `g_lower.png` graphics from the 2023 PyQt5 project.
5. **Victory:** Once all 10 ship segments are discovered, the player with the higher score wins — or if tied `5–5`, the match ends in a draw.

### Playing Online (2 Devices / 2 Tabs)
Switch to **Online 2-Player Room**, click **Create Online Room** to play as **Captain (`C`)**, and share the 4-character Room Code with Player 2 to join as **General (`G`)**. Both boards refresh automatically!
        """
    )


def render_hero(assets: Dict[str, str]) -> None:
    art_html = (
        f'<img class="bs-hero-art" src="{assets["banner"]}" alt="Battleship 2023 artwork" />'
        if "banner" in assets
        else ""
    )
    st.markdown(
        f"""
        <div class="bs-hero">
            <div class="bs-hero-inner">
                <div>
                    <h1 class="bs-hero-title">Battleship · Captain vs. General</h1>
                    <p class="bs-hero-sub">6×6 Shared-Board Naval Hunt · Evolved from the 2023 PyQt5 Client to Python Web</p>
                </div>
                {art_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_scoreboard(
    game: BattleshipGame,
    cap_label: str,
    gen_label: str,
    round_number: int,
    series_wins: Dict[Role, int],
    ties: int,
    my_role: Optional[Role] = None,
) -> None:
    cap_active = "active-cap" if (not game.game_over and game.current_turn == "C") else ""
    gen_active = "active-gen" if (not game.game_over and game.current_turn == "G") else ""

    cap_turn_tag = "YOUR TURN" if (cap_active and my_role == "C") else ("ACTIVE TURN" if cap_active else "")
    gen_turn_tag = "YOUR TURN" if (gen_active and my_role == "G") else ("ACTIVE TURN" if gen_active else "")

    cap_you = " (You)" if my_role == "C" else ""
    gen_you = " (You)" if my_role == "G" else ""

    st.markdown(
        f"""
        <div class="bs-scores">
            <div class="bs-score-box {cap_active}">
                <div class="bs-score-header">
                    <span class="bs-role-badge cap">CAPTAIN · C</span>
                    <span class="bs-turn-tag">{cap_turn_tag}</span>
                </div>
                <div class="bs-score-name">{html.escape(cap_label)}{cap_you}</div>
                <div class="bs-score-num">{game.scores['C']}</div>
                <div class="bs-score-meta">
                    Hits {game.hits['C']}/{game.shots['C']} ({game.accuracy('C')}%) · Wins: {series_wins['C']}
                </div>
            </div>
            <div class="bs-score-box {gen_active}">
                <div class="bs-score-header">
                    <span class="bs-role-badge gen">GENERAL · G</span>
                    <span class="bs-turn-tag">{gen_turn_tag}</span>
                </div>
                <div class="bs-score-name">{html.escape(gen_label)}{gen_you}</div>
                <div class="bs-score-num">{game.scores['G']}</div>
                <div class="bs-score-meta">
                    Hits {game.hits['G']}/{game.shots['G']} ({game.accuracy('G')}%) · Wins: {series_wins['G']}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if game.game_over:
        if game.winner == "C":
            status_text = f"Game over! The winner is Captain (C) — {game.scores['C']} to {game.scores['G']}."
        elif game.winner == "G":
            status_text = f"Game over! The winner is General (G) — {game.scores['G']} to {game.scores['C']}."
        else:
            status_text = f"Game over! There's no winner, it's a tie ({game.scores['C']}–{game.scores['G']})."
        status_cls = "gameover"
    else:
        if my_role is None:
            status_text = f"It's {role_name(game.current_turn)}'s turn ({game.current_turn}) — select a sector (0–5, 0–5)."
        elif my_role == game.current_turn:
            status_text = "It's your turn to play — select a sector (0–5, 0–5)."
        else:
            status_text = "The other player is making their move, please wait."
        status_cls = ""

    tie_note = f" · Ties: {ties}" if ties > 0 else ""
    st.markdown(
        f"""
        <div class="bs-status-bar {status_cls}">
            <span>{html.escape(status_text)}</span>
            <span class="bs-status-coord">Round {round_number} · Targets left: {game.remaining_ship_cells()}/{TOTAL_SHIP_CELLS}{tie_note}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_tile_html(
    marker: str,
    row: int,
    col: int,
    is_sunk: bool,
    is_last: bool,
    classic_icons: bool,
    assets: Dict[str, str],
) -> str:
    classes = ["bs-tile"]
    if is_sunk:
        classes.append("sunk-cell")
    if is_last:
        classes.append("last-move")

    if classic_icons and marker in assets:
        inner = f'<img class="bs-tile-img" src="{assets[marker]}" alt="{marker}" />'
    elif marker == "C":
        inner = '<div class="bs-crest cap-hit">C</div>'
    elif marker == "G":
        inner = '<div class="bs-crest gen-hit">G</div>'
    elif marker == "c":
        inner = '<div class="bs-buoy cap-miss">c</div>'
    else:
        inner = '<div class="bs-buoy gen-miss">g</div>'
    return f'<div class="{" ".join(classes)}" title="({row},{col}) — {marker}">{inner}</div>'


def render_board(
    game: BattleshipGame,
    can_interact: bool,
    on_fire,
    key_prefix: str,
    classic_icons: bool,
    assets: Dict[str, str],
) -> None:
    sunk_ids = game.sunk_ship_ids()
    col_letters = ["A", "B", "C", "D", "E", "F"]
    tile_style = st.session_state.get("tile_style", "waves")

    with st.container(key="board_grid"):
        # Nautical column headers (A to F)
        header_cells = "".join(f'<div class="bs-axis-label">{col_letters[c]}</div>' for c in range(BOARD_SIZE))
        st.markdown(
            f'<div class="bs-board-header-row"><div class="bs-axis-label"></div>{header_cells}</div>',
            unsafe_allow_html=True,
        )

        for r in range(BOARD_SIZE):
            cols = st.columns([0.46, 1, 1, 1, 1, 1, 1], vertical_alignment="center")
            with cols[0]:
                st.markdown(f'<div class="bs-row-label">{r + 1}</div>', unsafe_allow_html=True)

            for c in range(BOARD_SIZE):
                cell = game.board[r][c]
                sector = f"{col_letters[c]}{r + 1}"
                with cols[c + 1]:
                    if cell.fired_by is not None:
                        is_sunk = cell.hit and (cell.ship_id in sunk_ids)
                        is_last = game.last_move == (r, c)
                        st.markdown(
                            render_tile_html(
                                marker=cell.marker,
                                row=r,
                                col=c,
                                is_sunk=is_sunk,
                                is_last=is_last,
                                classic_icons=classic_icons,
                                assets=assets,
                            ),
                            unsafe_allow_html=True,
                        )
                    elif game.game_over and cell.ship_id is not None:
                        st.markdown(
                            f'<div class="bs-tile unfired-reveal"><span class="bs-tile-letter">■</span></div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        if tile_style == "waves":
                            btn_label = "≈"
                        elif tile_style == "dots":
                            btn_label = "•"
                        else:
                            btn_label = sector

                        if st.button(
                            btn_label,
                            key=f"{key_prefix}_cell_{r}_{c}",
                            help=f"Fire at sector {sector}",
                            use_container_width=True,
                            disabled=(not can_interact or game.game_over),
                        ):
                            on_fire(r, c)
                            st.rerun()


def render_fleet_card(game: BattleshipGame) -> None:
    rows_html = []
    for ship in game.ships:
        pip_cls = ""
        unit = "cell" if ship.length == 1 else "cells"
        badge = f"{ship.length} {unit}"
        row_cls = ""
        if ship.sunk:
            row_cls = "sunk"
            pip_cls = "sunk-cap" if ship.sunk_by == "C" else "sunk-gen"
            badge = f"Sunk by {role_name(ship.sunk_by)} ({ship.sunk_by})"
        pips = "".join(f'<span class="bs-pip {pip_cls}"></span>' for _ in range(ship.length))
        rows_html.append(
            f'<div class="bs-fleet-row {row_cls}">'
            f'<span><strong>{html.escape(ship.name)}</strong> · <span style="color:var(--bs-ink-muted)">{badge}</span></span>'
            f'<span class="bs-ship-pips">{pips}</span>'
            f"</div>"
        )

    afloat = sum(1 for s in game.ships if not s.sunk)
    card_html = (
        '<div class="bs-card">'
        f'<div class="bs-card-title"><span>Hidden Fleet Intel</span><span>{afloat}/{len(game.ships)} afloat</span></div>'
        f'<div class="bs-fleet-list">{"".join(rows_html)}</div>'
        "</div>"
    )
    st.markdown(card_html, unsafe_allow_html=True)


def render_message_log(game: BattleshipGame, show_protocol: bool) -> None:
    lines = []
    for entry in reversed(game.logs[-40:]):
        proto_html = (
            f'<span class="bs-log-proto">↳ wire: {html.escape(entry.protocol)}</span>'
            if show_protocol
            else ""
        )
        lines.append(
            f'<div class="bs-log-line">'
            f'<span class="bs-log-ts">[{entry.timestamp}]</span>'
            f'<span class="bs-log-{entry.kind}">{html.escape(entry.text)}</span>'
            f"{proto_html}"
            f"</div>"
        )

    body = "".join(lines) if lines else '<div class="bs-log-line">no message yet</div>'
    st.markdown(
        f"""
        <div class="bs-card">
            <div class="bs-card-title">
                <span>Message From Server</span>
                <span>{len(game.logs)} events</span>
            </div>
            <div class="bs-log-box">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_local_mode(assets: Dict[str, str]) -> None:
    game: BattleshipGame = st.session_state["local_game"]

    # Record win/tie once per finished match
    if game.game_over and st.session_state["local_counted_game_id"] != id(game):
        st.session_state["local_counted_game_id"] = id(game)
        if game.winner in ("C", "G"):
            st.session_state["local_wins"][game.winner] += 1
        elif game.winner == "TIE":
            st.session_state["local_ties"] += 1

    left, right = st.columns([1.45, 1.0], gap="large")

    with left:
        render_scoreboard(
            game=game,
            cap_label=st.session_state["local_cap_name"],
            gen_label=st.session_state["local_gen_name"],
            round_number=st.session_state["local_round"],
            series_wins=st.session_state["local_wins"],
            ties=st.session_state["local_ties"],
            my_role=None,
        )

        if st.session_state["local_exited"]:
            st.warning("Game exited. Start a New Match whenever you're ready to deploy again.")
            if st.button("Start New Match", type="primary", use_container_width=True):
                st.session_state["local_exited"] = False
                st.session_state["local_game"] = BattleshipGame(starting_role="C")
                st.session_state["local_counted_game_id"] = None
                st.rerun()
        else:
            def handle_local_fire(r: int, c: int) -> None:
                game.make_move(game.current_turn, r, c)

            render_board(
                game=game,
                can_interact=True,
                on_fire=handle_local_fire,
                key_prefix=f"local_r{st.session_state['local_round']}",
                classic_icons=st.session_state["classic_icons"],
                assets=assets,
            )

            if game.game_over:
                st.markdown(
                    """
                    <div class="bs-card" style="margin-top:0.85rem;">
                        <div class="bs-card-title"><span>Do You Want To Play Again?</span></div>
                        <p style="margin:0 0 0.25rem 0;font-size:0.9rem;">
                            Choose <strong>Yes</strong> to clear the 6×6 board and deploy a fresh fleet, or <strong>No</strong> to end the session.
                        </p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                p1, p2 = st.columns(2)
                with p1:
                    if st.button("Yes — Play Again", type="primary", use_container_width=True):
                        st.session_state["local_round"] += 1
                        next_starter: Role = "G" if st.session_state["local_round"] % 2 == 0 else "C"
                        st.session_state["local_game"] = BattleshipGame(starting_role=next_starter)
                        st.session_state["local_counted_game_id"] = None
                        st.rerun()
                with p2:
                    if st.button("No — Exit Game", use_container_width=True):
                        st.session_state["local_exited"] = True
                        st.rerun()

    with right:
        render_fleet_card(game)

        with st.container():
            st.markdown(
                """
                <div class="bs-card">
                    <div class="bs-card-title"><span>Local 2-Player Controls</span><span>Same Screen</span></div>
                    <p style="margin:0;font-size:0.84rem;color:var(--bs-ink-muted);">
                        Captain (<strong>C</strong>) and General (<strong>G</strong>) alternate clicks directly on the shared 6×6 grid.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            n1, n2 = st.columns(2)
            with n1:
                st.session_state["local_cap_name"] = st.text_input(
                    "Captain (C) Name",
                    value=st.session_state["local_cap_name"],
                    max_chars=20,
                    key="local_cap_input",
                )
            with n2:
                st.session_state["local_gen_name"] = st.text_input(
                    "General (G) Name",
                    value=st.session_state["local_gen_name"],
                    max_chars=20,
                    key="local_gen_input",
                )

            b1, b2 = st.columns(2)
            with b1:
                if st.button("New Match", type="primary", use_container_width=True, key="local_new_btn"):
                    st.session_state["local_round"] += 1
                    st.session_state["local_exited"] = False
                    st.session_state["local_game"] = BattleshipGame(starting_role="C")
                    st.session_state["local_counted_game_id"] = None
                    st.rerun()
            with b2:
                if st.button("Reset Scores", use_container_width=True, key="local_reset_scores_btn"):
                    st.session_state["local_wins"] = {"C": 0, "G": 0}
                    st.session_state["local_ties"] = 0
                    st.session_state["local_round"] = 1
                    st.session_state["local_exited"] = False
                    st.session_state["local_game"] = BattleshipGame(starting_role="C")
                    st.session_state["local_counted_game_id"] = None
                    st.rerun()

        render_message_log(game, show_protocol=st.session_state["show_protocol"])


@st.fragment(run_every=1.2)
def render_online_room_live(room_code: str, my_role: Role, assets: Dict[str, str]) -> None:
    manager = get_room_manager()
    room: Optional[GameRoom] = manager.get_room(room_code)

    if room is None:
        st.error(f"Room {room_code} is no longer available.")
        if st.button("Return to Lobby", type="primary"):
            st.session_state["room_code"] = None
            st.session_state["my_role"] = None
            st.rerun(scope="app")
        return

    # Waiting for General (Player 2) to join
    if room.status == "waiting":
        st.markdown(
            f"""
            <div class="bs-card">
                <div class="bs-card-title">
                    <span>Connection · Room Lobby</span>
                    <span>Assigned Role: Captain (C)</span>
                </div>
                <p style="margin:0 0 0.35rem 0;font-size:0.9rem;">
                    Share this Room Code with Player 2 so they can join as <strong>General (G)</strong> from another browser tab or device:
                </p>
                <div class="bs-room-code">{html.escape(room.code)}</div>
                <p style="margin:0.45rem 0 0 0;font-size:0.82rem;color:var(--bs-ink-muted);">
                    Waiting for General to connect… this page updates automatically every second.
                    Tip: you can also share the URL with <code>?room={html.escape(room.code)}</code> appended.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Cancel Room & Exit", use_container_width=False):
            manager.exit_room(room.code, my_role)
            st.session_state["room_code"] = None
            st.session_state["my_role"] = None
            st.rerun(scope="app")
        return

    game = room.game
    if game is None:
        return

    left, right = st.columns([1.45, 1.0], gap="large")

    with left:
        render_scoreboard(
            game=game,
            cap_label=room.player_display("C"),
            gen_label=room.player_display("G"),
            round_number=room.round_number,
            series_wins=room.match_wins,
            ties=room.ties,
            my_role=my_role,
        )

        if room.status == "closed":
            leaver = role_name(room.exited_by) if room.exited_by else "A player"
            st.warning(f"Someone decided to exit the game ({leaver} left room {room.code}).")
            if st.button("Return to Online Lobby", type="primary", use_container_width=True):
                st.session_state["room_code"] = None
                st.session_state["my_role"] = None
                st.rerun(scope="app")

        can_fire = (
            room.status == "playing"
            and not game.game_over
            and game.current_turn == my_role
        )

        def handle_online_fire(r: int, c: int) -> None:
            manager.submit_move(room.code, my_role, r, c)

        render_board(
            game=game,
            can_interact=can_fire,
            on_fire=handle_online_fire,
            key_prefix=f"online_{room.code}_r{room.round_number}",
            classic_icons=st.session_state["classic_icons"],
            assets=assets,
        )

        if room.status == "playing" and game.game_over:
            my_vote = room.play_again_votes.get(my_role)
            other = "G" if my_role == "C" else "C"
            other_vote = room.play_again_votes.get(other)

            if my_vote:
                st.info(
                    f"You voted YES to play again. Waiting for {room.player_display(other)} ({other})…"
                )
            else:
                extra = (
                    f"{room.player_display(other)} ({other}) is ready for a rematch!"
                    if other_vote
                    else "Both players must select Yes to clear the board for the next round."
                )
                st.markdown(
                    f"""
                    <div class="bs-card" style="margin-top:0.85rem;">
                        <div class="bs-card-title"><span>Do You Want To Play Again?</span></div>
                        <p style="margin:0;font-size:0.88rem;">{html.escape(extra)}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                v1, v2 = st.columns(2)
                with v1:
                    if st.button("Yes — Play Again", type="primary", use_container_width=True):
                        manager.vote_play_again(room.code, my_role, True)
                        st.rerun()
                with v2:
                    if st.button("No — Exit Game", use_container_width=True):
                        manager.vote_play_again(room.code, my_role, False)
                        st.rerun()

    with right:
        st.markdown(
            f"""
            <div class="bs-card">
                <div class="bs-card-title">
                    <span>Connection · Room {html.escape(room.code)}</span>
                    <span>You: {role_name(my_role)} ({my_role})</span>
                </div>
                <div style="font-size:0.84rem;color:var(--bs-ink-muted);line-height:1.5;">
                    <div><strong>Captain (C):</strong> {html.escape(room.player_display('C'))}</div>
                    <div><strong>General (G):</strong> {html.escape(room.player_display('G'))}</div>
                    <div><strong>Status:</strong> {'Connected · Live Sync' if room.status == 'playing' else 'Session Closed'}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if room.status == "playing":
            if st.button("Exit Game", use_container_width=True, key=f"exit_{room.code}"):
                manager.exit_room(room.code, my_role)
                st.session_state["room_code"] = None
                st.session_state["my_role"] = None
                st.rerun(scope="app")

        render_fleet_card(game)
        if st.session_state["show_protocol"]:
            render_message_log(game, show_protocol=True)


def render_online_lobby(assets: Dict[str, str]) -> None:
    manager = get_room_manager()

    if st.session_state["room_code"] and st.session_state["my_role"]:
        render_online_room_live(
            st.session_state["room_code"],
            st.session_state["my_role"],
            assets,
        )
        return

    c1, c2 = st.columns(2, gap="large")

    with c1:
        st.markdown(
            """
            <div class="bs-card">
                <div class="bs-card-title"><span>Host New Match</span><span>Play as Captain (C)</span></div>
                <p style="margin:0;font-size:0.88rem;color:var(--bs-ink-muted);">
                    Create a private 2-player room and share the 4-character Room Code with your opponent.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        host_name = st.text_input(
            "Your Name (Captain)",
            value=st.session_state["player_name"] or "Captain",
            max_chars=24,
            key="host_name_input",
        )
        if st.button("Create Online Room", type="primary", use_container_width=True, key="create_room_btn"):
            st.session_state["player_name"] = host_name
            room = manager.create_room(host_name)
            st.session_state["room_code"] = room.code
            st.session_state["my_role"] = "C"
            st.session_state["room_error"] = ""
            st.rerun()

    with c2:
        st.markdown(
            """
            <div class="bs-card">
                <div class="bs-card-title"><span>Connect to Room</span><span>Play as General (G)</span></div>
                <p style="margin:0;font-size:0.88rem;color:var(--bs-ink-muted);">
                    Enter the 4-character Room Code from Captain to join their 6×6 Battleship server.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        join_name = st.text_input(
            "Your Name (General)",
            value=st.session_state["player_name"] or "General",
            max_chars=24,
            key="join_name_input",
        )
        code_val = st.text_input(
            "Enter Room Code",
            value=st.session_state["join_code_input"],
            placeholder="e.g. K7NP",
            max_chars=6,
            key="room_code_field",
        )
        if st.button("Connect to Room", type="primary", use_container_width=True, key="join_room_btn"):
            st.session_state["player_name"] = join_name
            st.session_state["join_code_input"] = code_val.strip().upper()
            room, err = manager.join_room(code_val, join_name)
            if room is not None:
                st.session_state["room_code"] = room.code
                st.session_state["my_role"] = "G"
                st.session_state["room_error"] = ""
                st.rerun()
            else:
                st.session_state["room_error"] = err

        if st.session_state["room_error"]:
            st.error(st.session_state["room_error"])

    # Live list of waiting open rooms for 1-click joining
    open_rooms = manager.list_open_rooms()
    if open_rooms:
        st.markdown(
            """
            <div class="bs-card" style="margin-top:0.5rem;">
                <div class="bs-card-title"><span>Open Rooms Waiting for General (G)</span><span>1-Click Connect</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        for rm in open_rooms:
            rc1, rc2 = st.columns([3, 1], vertical_alignment="center")
            with rc1:
                st.markdown(
                    f"**Room `{rm.code}`** — Hosted by **{rm.player_display('C')}** (Captain `C`)"
                )
            with rc2:
                if st.button("Join as G", key=f"quick_join_{rm.code}", use_container_width=True):
                    room, err = manager.join_room(rm.code, st.session_state["player_name"] or "General")
                    if room is not None:
                        st.session_state["room_code"] = room.code
                        st.session_state["my_role"] = "G"
                        st.session_state["room_error"] = ""
                        st.rerun()
                    else:
                        st.session_state["room_error"] = err
                        st.rerun()


def main() -> None:
    init_session_state()
    if st.session_state["theme"] not in THEME_OPTIONS:
        st.session_state["theme"] = THEME_OPTIONS[0]
    assets = load_encoded_assets()

    # Apply active dark naval theme CSS (Ocean Teal default, Rose Pink, Battleship Gray)
    st.markdown(build_theme_css(st.session_state["theme"]), unsafe_allow_html=True)

    # Clean top bar: 2-Player Mode, How to Play, and Settings dropdown
    is_online = st.session_state["mode"] == "Online 2-Player Room"
    bar1, bar2, bar3 = st.columns([3.0, 1.0, 1.0], vertical_alignment="bottom")

    with bar1:
        selected_mode = st.radio(
            "2-Player Mode",
            options=["Local 2-Player (Same Screen)", "Online 2-Player Room"],
            index=0 if not is_online else 1,
            horizontal=True,
            key="mode_selector",
        )
        if selected_mode != st.session_state["mode"]:
            st.session_state["mode"] = selected_mode
            st.rerun()

    with bar2:
        if st.button("? How to Play", use_container_width=True, key="manual_btn"):
            show_manual_dialog()

    with bar3:
        with st.popover("⚙️ Settings", use_container_width=True):
            selected_theme = st.selectbox(
                "Sea Colour",
                options=THEME_OPTIONS,
                index=THEME_OPTIONS.index(st.session_state["theme"]),
                key="theme_selector",
            )
            if selected_theme != st.session_state["theme"]:
                st.session_state["theme"] = selected_theme
                st.rerun()

            tile_labels = {
                "waves": "Ocean Waves",
                "dots": "Radar Dots",
                "coords": "A1–F6 Grid",
            }
            tile_keys = list(tile_labels.keys())
            selected_tile = st.selectbox(
                "Ocean Tile Style",
                options=tile_keys,
                format_func=lambda k: tile_labels[k],
                index=tile_keys.index(st.session_state.get("tile_style", "waves")),
                key="tile_style_selector",
            )
            if selected_tile != st.session_state["tile_style"]:
                st.session_state["tile_style"] = selected_tile
                st.rerun()

            st.session_state["music_enabled"] = st.toggle(
                "Game Music",
                value=st.session_state["music_enabled"],
                help="Cinematic naval synth soundtrack",
            )
            st.session_state["sfx_enabled"] = st.toggle(
                "Sound Effects",
                value=st.session_state["sfx_enabled"],
                help="Cannon booms, splashes, and victory fanfare",
            )
            st.session_state["show_protocol"] = st.toggle(
                "Battle & Wire Log",
                value=st.session_state["show_protocol"],
                help="Show the combat & 2023 server protocol log",
            )
            if is_online:
                st.session_state["classic_icons"] = st.toggle(
                    "2023 Original Icons",
                    value=st.session_state["classic_icons"],
                    help="Use the original c_upper/c_lower/g_upper/g_lower PNG files from 2023",
                )

    st.markdown("<div style='height:0.25rem'></div>", unsafe_allow_html=True)

    if st.session_state["mode"] == "Local 2-Player (Same Screen)":
        components.html(
            build_arcade_html(
                theme_name=st.session_state["theme"],
                tile_style=st.session_state["tile_style"],
                music_enabled=st.session_state["music_enabled"],
                sfx_enabled=st.session_state["sfx_enabled"],
                show_log=st.session_state["show_protocol"],
                brand_icon_src=assets.get("icon", ""),
            ),
            height=900,
            scrolling=False,
        )
    else:
        render_online_lobby(assets)


if __name__ == "__main__":
    main()
