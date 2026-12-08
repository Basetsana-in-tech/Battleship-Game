"""Battleship Game — Streamlit Web App (Solo vs AI, Local 2-Player, Online 2-Player Room).

Evolved from the original PyQt5 6x6 General vs Captain Battleship assignment
into an interactive web app deployable on Streamlit Community Cloud with
live shareable 2-player rooms via `?room=XXXX`.
"""

from __future__ import annotations

import base64
import html
import uuid
from pathlib import Path
from typing import Dict, Optional

import streamlit as st

from game_engine import (
    BOARD_SIZE,
    COL_LABELS,
    ROLE_NAMES,
    BattleshipGame,
    RoomManager,
    choose_ai_move,
)

ASSETS_DIR = Path(__file__).parent / "assets"

THEMES: Dict[str, Dict[str, str]] = {
    "Naval Teal (Classic)": {
        "bg_gradient": "linear-gradient(135deg, #1b4b52 0%, #2b6f75 45%, #419399 100%)",
        "panel_bg": "rgba(10, 32, 38, 0.72)",
        "card_border": "rgba(148, 226, 232, 0.35)",
        "accent": "#67e8f9",
        "text": "#f1f5f9",
        "muted": "#cbd5e1",
    },
    "Deep Radar (Dark)": {
        "bg_gradient": "linear-gradient(135deg, #090f1d 0%, #111f36 55%, #0b2538 100%)",
        "panel_bg": "rgba(15, 23, 42, 0.82)",
        "card_border": "rgba(56, 189, 248, 0.32)",
        "accent": "#38bdf8",
        "text": "#f8fafc",
        "muted": "#94a3b8",
    },
    "Rose Quartz (Pink)": {
        "bg_gradient": "linear-gradient(135deg, #4a1936 0%, #7c2d57 50%, #be5b86 100%)",
        "panel_bg": "rgba(44, 15, 34, 0.76)",
        "card_border": "rgba(249, 168, 212, 0.38)",
        "accent": "#f9a8d4",
        "text": "#fdf2f8",
        "muted": "#fbcfe8",
    },
    "Battleship Gray": {
        "bg_gradient": "linear-gradient(135deg, #1f2937 0%, #374151 50%, #4b5563 100%)",
        "panel_bg": "rgba(17, 24, 39, 0.78)",
        "card_border": "rgba(209, 213, 219, 0.32)",
        "accent": "#e5e7eb",
        "text": "#f9fafb",
        "muted": "#d1d5db",
    },
}

MODES = [
    "Solo vs AI",
    "Local 2-Player",
    "Online 2-Player Room",
]


@st.cache_resource
def get_room_manager() -> RoomManager:
    """Process-wide shared room store for Online 2-Player Rooms."""
    return RoomManager()


@st.cache_data
def load_image_b64(filename: str) -> Optional[str]:
    path = ASSETS_DIR / filename
    if not path.exists():
        return None
    return base64.b64encode(path.read_bytes()).decode("ascii")


def init_session_state() -> None:
    if "player_token" not in st.session_state:
        st.session_state["player_token"] = uuid.uuid4().hex
    if "player_name" not in st.session_state:
        st.session_state["player_name"] = ""
    if "theme" not in st.session_state:
        st.session_state["theme"] = "Naval Teal (Classic)"
    if "ai_difficulty" not in st.session_state:
        st.session_state["ai_difficulty"] = "Admiral"
    if "solo_game" not in st.session_state:
        st.session_state["solo_game"] = BattleshipGame(starting_turn="G")
    if "local_game" not in st.session_state:
        st.session_state["local_game"] = BattleshipGame(starting_turn="G")
    if "active_room_code" not in st.session_state:
        st.session_state["active_room_code"] = None
    if "room_notice" not in st.session_state:
        st.session_state["room_notice"] = None

    # Handle incoming ?room=XXXX query parameter on initial load
    url_room = st.query_params.get("room")
    if "initialized_from_url" not in st.session_state:
        st.session_state["initialized_from_url"] = True
        if url_room:
            norm = RoomManager.normalize_code(str(url_room))
            st.session_state["game_mode"] = "Online 2-Player Room"
            if norm:
                manager = get_room_manager()
                room, _, msg = manager.join_room(
                    norm,
                    st.session_state["player_token"],
                    st.session_state["player_name"],
                )
                if room is not None:
                    st.session_state["active_room_code"] = room.code
                    st.session_state["room_notice"] = ("success", msg)
                else:
                    st.session_state["room_notice"] = ("warning", msg)
        else:
            st.session_state["game_mode"] = "Solo vs AI"
    elif "game_mode" not in st.session_state:
        st.session_state["game_mode"] = "Solo vs AI"


def inject_css(theme_name: str) -> None:
    t = THEMES.get(theme_name, THEMES["Naval Teal (Classic)"])
    st.markdown(
        f"""
        <style>
        .stApp {{
            background: {t['bg_gradient']};
            color: {t['text']};
        }}
        section[data-testid="stSidebar"] {{
            background: rgba(8, 17, 26, 0.85);
            border-right: 1px solid {t['card_border']};
        }}
        .naval-card {{
            background: {t['panel_bg']};
            border: 1px solid {t['card_border']};
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.9rem;
            backdrop-filter: blur(8px);
        }}
        .hero-banner {{
            position: relative;
            border-radius: 16px;
            overflow: hidden;
            border: 1px solid {t['card_border']};
            margin-bottom: 1rem;
            box-shadow: 0 12px 28px rgba(0, 0, 0, 0.35);
        }}
        .hero-banner img {{
            width: 100%;
            max-height: 175px;
            object-fit: cover;
            display: block;
        }}
        .hero-caption {{
            background: rgba(7, 16, 24, 0.86);
            padding: 0.65rem 1rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.5rem;
        }}
        .hero-title {{
            font-size: 1.2rem;
            font-weight: 800;
            letter-spacing: 0.06em;
            color: {t['accent']};
        }}
        .hero-sub {{
            font-size: 0.85rem;
            color: {t['muted']};
        }}
        .turn-pill {{
            display: inline-block;
            padding: 0.35rem 0.85rem;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.92rem;
            letter-spacing: 0.03em;
            border: 1px solid {t['card_border']};
            background: rgba(15, 23, 42, 0.65);
        }}
        .score-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 0.7rem;
            margin-bottom: 0.7rem;
        }}
        .score-box {{
            background: rgba(15, 23, 42, 0.6);
            border: 1px solid {t['card_border']};
            border-radius: 12px;
            padding: 0.7rem 0.9rem;
            text-align: center;
        }}
        .score-label {{
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {t['muted']};
        }}
        .score-value {{
            font-size: 1.85rem;
            font-weight: 800;
            line-height: 1.2;
        }}
        .coord-hdr {{
            text-align: center;
            font-weight: 700;
            font-size: 0.85rem;
            color: {t['accent']};
            padding-bottom: 0.25rem;
        }}
        .row-hdr {{
            display: flex;
            align-items: center;
            justify-content: center;
            height: 52px;
            font-weight: 700;
            font-size: 0.85rem;
            color: {t['accent']};
        }}
        .grid-cell-played {{
            height: 52px;
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 800;
            font-size: 1.05rem;
            margin-bottom: 0.45rem;
            user-select: none;
            box-shadow: inset 0 1px 0 rgba(255,255,255,0.14);
        }}
        .cell-G {{
            background: linear-gradient(135deg, #d97706, #f59e0b);
            color: #111827;
            border: 2px solid #fef08a;
        }}
        .cell-g {{
            background: rgba(14, 116, 144, 0.55);
            color: #bae6fd;
            border: 1px solid rgba(125, 211, 252, 0.45);
        }}
        .cell-C {{
            background: linear-gradient(135deg, #be123c, #f43f5e);
            color: #fff1f2;
            border: 2px solid #fecdd3;
        }}
        .cell-c {{
            background: rgba(71, 85, 105, 0.58);
            color: #e2e8f0;
            border: 1px solid rgba(203, 213, 225, 0.35);
        }}
        .cell-last {{
            box-shadow: 0 0 0 2px #ffffff, 0 0 12px rgba(255, 255, 255, 0.55);
        }}
        .fleet-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.32rem 0;
            border-bottom: 1px dashed rgba(255, 255, 255, 0.12);
            font-size: 0.9rem;
        }}
        .fleet-row:last-child {{
            border-bottom: none;
        }}
        .room-badge {{
            display: inline-block;
            font-family: monospace;
            font-size: 1.35rem;
            font-weight: 800;
            letter-spacing: 0.18em;
            padding: 0.25rem 0.75rem;
            border-radius: 8px;
            background: rgba(15, 23, 42, 0.85);
            border: 1px solid {t['accent']};
            color: {t['accent']};
        }}
        .log-box {{
            max-height: 220px;
            overflow-y: auto;
            font-size: 0.86rem;
            line-height: 1.5;
            padding-right: 0.3rem;
        }}
        .log-entry {{
            padding: 0.22rem 0;
            border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        }}
        /* Uniform square-ish ocean buttons inside the board */
        div[data-testid="stButton"] > button {{
            border-radius: 10px;
            font-weight: 700;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero() -> None:
    banner_b64 = load_image_b64("battleship.jpg")
    if banner_b64:
        st.markdown(
            f"""
            <div class="hero-banner">
                <img src="data:image/jpeg;base64,{banner_b64}" alt="Battleship Naval Combat Banner" />
                <div class="hero-caption">
                    <span class="hero-title">⚓ BATTLESHIP — GENERAL vs CAPTAIN</span>
                    <span class="hero-sub">6×6 Shared Naval Grid • Solo AI • Local 2P • Online Room (?room=XXXX)</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.title("⚓ Battleship — General vs Captain")


def render_sidebar() -> str:
    with st.sidebar:
        st.header("🎮 Command Center")

        previous_mode = st.session_state["game_mode"]
        selected_mode = st.radio(
            "Game Mode",
            MODES,
            index=MODES.index(previous_mode),
        )
        if selected_mode != previous_mode:
            st.session_state["game_mode"] = selected_mode
            if selected_mode != "Online 2-Player Room":
                st.query_params.pop("room", None)
            elif st.session_state.get("active_room_code"):
                st.query_params["room"] = st.session_state["active_room_code"]
            st.rerun()

        if selected_mode == "Solo vs AI":
            st.session_state["ai_difficulty"] = st.select_slider(
                "Captain AI Difficulty",
                options=["Ensign", "Admiral"],
                value=st.session_state["ai_difficulty"],
                help="Ensign fires randomly; Admiral uses Hunt & Target logic.",
            )
        elif selected_mode == "Online 2-Player Room":
            st.session_state["player_name"] = st.text_input(
                "Your Display Name (optional)",
                value=st.session_state["player_name"],
                placeholder="e.g. Basetsana",
                max_chars=20,
            )

        st.divider()
        st.session_state["theme"] = st.selectbox(
            "Background Theme",
            options=list(THEMES.keys()),
            index=list(THEMES.keys()).index(st.session_state["theme"]),
        )

        with st.expander("📖 Game Manual & Rules", expanded=False):
            st.markdown(
                """
                **Objective:** Score more direct ship hits than your opponent on the shared **6×6** ocean grid.

                - **Roles:** **General (`G`)** vs **Captain (`C`)** take alternating turns firing at coordinates (`A1`–`F6`).
                - **Hits (+1 pt):** Marked with **UPPERCASE** (`🔥 G` or `💥 C`).
                - **Misses (0 pts):** Marked with **lowercase** (`🌊 g` or `💧 c`).
                - **Hidden Fleet (10 targets):** Battleship (4), Cruiser (3), Destroyer (2), Submarine (1).
                - **Victory:** Once all 10 ship cells are struck, the higher score wins (equal scores end in a tie).
                - **Online 2-Player Room:** Create a room and share `?room=XXXX` appended to your app URL with a friend!
                """
            )

        show_classic_icons = st.checkbox("Show original 2023 marker icons", value=False)
        if show_classic_icons:
            cols = st.columns(2)
            icon_specs = [
                ("g_upper.png", "General Hit (G)"),
                ("g_lower.png", "General Miss (g)"),
                ("c_upper.png", "Captain Hit (C)"),
                ("c_lower.png", "Captain Miss (c)"),
            ]
            for idx, (fname, caption) in enumerate(icon_specs):
                img_path = ASSETS_DIR / fname
                if img_path.exists():
                    with cols[idx % 2]:
                        st.image(str(img_path), caption=caption, width="stretch")

    return selected_mode


def render_cell_html(marker: str, is_last: bool) -> str:
    labels = {
        "G": "🔥 G",
        "g": "🌊 g",
        "C": "💥 C",
        "c": "💧 c",
    }
    last_cls = " cell-last" if is_last else ""
    return f'<div class="grid-cell-played cell-{marker}{last_cls}">{labels[marker]}</div>'


def render_board(
    game: BattleshipGame,
    can_interact: bool,
    key_prefix: str,
    on_fire,
) -> None:
    """Render the interactive 6x6 naval grid."""
    # Column headers
    header_cols = st.columns([0.45] + [1] * BOARD_SIZE)
    header_cols[0].markdown('<div class="coord-hdr">#</div>', unsafe_allow_html=True)
    for c_idx, col_lbl in enumerate(COL_LABELS):
        header_cols[c_idx + 1].markdown(
            f'<div class="coord-hdr">{col_lbl}</div>',
            unsafe_allow_html=True,
        )

    for r in range(BOARD_SIZE):
        row_cols = st.columns([0.45] + [1] * BOARD_SIZE)
        row_cols[0].markdown(f'<div class="row-hdr">{r + 1}</div>', unsafe_allow_html=True)
        for c in range(BOARD_SIZE):
            marker = game.get_cell_marker(r, c)
            if marker is not None:
                row_cols[c + 1].markdown(
                    render_cell_html(marker, is_last=(game.last_move == (r, c))),
                    unsafe_allow_html=True,
                )
            else:
                btn_label = f"{COL_LABELS[c]}{r + 1}"
                if row_cols[c + 1].button(
                    btn_label,
                    key=f"{key_prefix}_cell_{r}_{c}",
                    disabled=not can_interact,
                    width="stretch",
                ):
                    on_fire(r, c)


def render_scoreboard_and_log(
    game: BattleshipGame,
    general_label: str = "General (G)",
    captain_label: str = "Captain (C)",
) -> None:
    safe_general = html.escape(general_label)
    safe_captain = html.escape(captain_label)
    st.markdown(
        f"""
        <div class="naval-card">
            <div class="score-grid">
                <div class="score-box">
                    <div class="score-label">⭐ {safe_general}</div>
                    <div class="score-value" style="color:#fbbf24;">{game.scores['G']}</div>
                </div>
                <div class="score-box">
                    <div class="score-label">⚓ {safe_captain}</div>
                    <div class="score-value" style="color:#fb7185;">{game.scores['C']}</div>
                </div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:0.86rem; opacity:0.9;">
                <span>🎯 Ship targets left: <b>{game.hits_remaining}/{game.total_ship_cells}</b></span>
                <span>💣 Shots fired: <b>{game.move_count}/36</b></span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Fleet status radar
    fleet_rows = []
    for ship in game.ships:
        sunk = ship.is_sunk(game.shots)
        pips = "🟥" * ship.size if sunk else "⬜" * ship.size
        status = "SUNK" if sunk else "AFLOAT"
        fleet_rows.append(
            f'<div class="fleet-row"><span><b>{ship.name}</b> ({ship.size})</span>'
            f'<span>{pips} <small>{status}</small></span></div>'
        )
    st.markdown(
        f"""
        <div class="naval-card">
            <div style="font-weight:700; margin-bottom:0.4rem;">🚢 Fleet Status</div>
            {''.join(fleet_rows)}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Battle log (newest first)
    recent_logs = list(reversed(game.logs[-14:]))
    log_html = "".join(
        f'<div class="log-entry">{html.escape(entry)}</div>' for entry in recent_logs
    )
    st.markdown(
        f"""
        <div class="naval-card">
            <div style="font-weight:700; margin-bottom:0.4rem;">📡 Battle Feed</div>
            <div class="log-box">{log_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_turn_banner(
    game: BattleshipGame,
    general_label: str = "General (G)",
    captain_label: str = "Captain (C)",
    viewer_role: Optional[str] = None,
    waiting_for_opponent: bool = False,
) -> None:
    if waiting_for_opponent:
        st.info("⏳ Waiting for the second player to join this room...")
        return

    if game.game_over:
        if game.winner == "G":
            st.success(f"🏆 Victory! **{general_label}** wins {game.scores['G']}–{game.scores['C']}!")
        elif game.winner == "C":
            st.success(f"🏆 Victory! **{captain_label}** wins {game.scores['C']}–{game.scores['G']}!")
        else:
            st.info(f"🤝 Draw! Both commanders finished tied at {game.scores['G']}–{game.scores['C']}!")
        return

    active_name = html.escape(general_label if game.current_turn == "G" else captain_label)
    if viewer_role in ("G", "C"):
        if viewer_role == game.current_turn:
            st.markdown(
                f'<div class="turn-pill">🎯 YOUR TURN — {active_name}: Pick a target cell!</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div class="turn-pill">⏳ Waiting for {active_name} to fire...</div>',
                unsafe_allow_html=True,
            )
    else:
        st.markdown(
            f'<div class="turn-pill">🎯 Current Turn: {active_name}</div>',
            unsafe_allow_html=True,
        )


def render_solo_mode() -> None:
    game: BattleshipGame = st.session_state["solo_game"]
    ai_diff = st.session_state["ai_difficulty"]

    def on_fire(r: int, c: int) -> None:
        ok, _ = game.make_move(r, c, role="G")
        if ok and not game.game_over:
            ai_target = choose_ai_move(game, difficulty=ai_diff)
            if ai_target is not None:
                game.make_move(ai_target[0], ai_target[1], role="C")
        st.rerun()

    left, right = st.columns([1.45, 1], gap="large")
    with left:
        render_turn_banner(
            game,
            general_label="You — General (G)",
            captain_label=f"AI ({ai_diff}) — Captain (C)",
            viewer_role="G",
        )
        st.write("")
        render_board(
            game,
            can_interact=(not game.game_over and game.current_turn == "G"),
            key_prefix="solo",
            on_fire=on_fire,
        )
        if st.button("🔄 New Match vs AI", width="stretch"):
            st.session_state["solo_game"] = BattleshipGame(starting_turn="G")
            st.rerun()

    with right:
        render_scoreboard_and_log(
            game,
            general_label="You (G)",
            captain_label=f"AI {ai_diff} (C)",
        )


def render_local_mode() -> None:
    game: BattleshipGame = st.session_state["local_game"]

    def on_fire(r: int, c: int) -> None:
        game.make_move(r, c)
        st.rerun()

    left, right = st.columns([1.45, 1], gap="large")
    with left:
        render_turn_banner(game)
        st.write("")
        render_board(
            game,
            can_interact=not game.game_over,
            key_prefix="local",
            on_fire=on_fire,
        )
        if st.button("🔄 New Local 2-Player Match", width="stretch"):
            st.session_state["local_game"] = BattleshipGame(starting_turn="G")
            st.rerun()

    with right:
        render_scoreboard_and_log(game)


def render_online_lobby(manager: RoomManager) -> None:
    st.markdown(
        """
        <div class="naval-card">
            <h3 style="margin-top:0;">🌐 Online 2-Player Room</h3>
            <p style="margin-bottom:0;">
                Create a private room to get a <b>4-letter Room Code</b>, then share
                <code>?room=XXXX</code> at the end of this page's link with a friend so they can join directly!
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_create, col_join = st.columns(2, gap="large")
    with col_create:
        st.subheader("🆕 Host a New Room")
        st.caption("You will play as **General (G)** and fire first.")
        if st.button("🚀 Create Online Room", type="primary", width="stretch"):
            room = manager.create_room(
                player_token=st.session_state["player_token"],
                player_name=st.session_state["player_name"] or "General",
            )
            st.session_state["active_room_code"] = room.code
            st.session_state["room_notice"] = (
                "success",
                f"Room {room.code} created! Share ?room={room.code} with your friend.",
            )
            st.query_params["room"] = room.code
            st.rerun()

    with col_join:
        st.subheader("🔑 Join Friend's Room")
        st.caption("Enter a 4-character Room Code to join as **Captain (C)**.")
        code_input = st.text_input(
            "Room Code",
            placeholder="e.g. K7M4",
            max_chars=8,
            label_visibility="collapsed",
        )
        if st.button("⚓ Join Room", width="stretch"):
            room, _, msg = manager.join_room(
                code_input,
                st.session_state["player_token"],
                st.session_state["player_name"],
            )
            if room is not None:
                st.session_state["active_room_code"] = room.code
                st.session_state["room_notice"] = ("success", msg)
                st.query_params["room"] = room.code
                st.rerun()
            else:
                st.warning(msg)


@st.fragment(run_every=2)
def render_online_room_live(room_code: str) -> None:
    """Auto-refreshing multiplayer room board and scoreboard."""
    manager = get_room_manager()
    room = manager.get_room(room_code)
    if room is None:
        st.warning(f"Room `{room_code}` is no longer active.")
        st.session_state["active_room_code"] = None
        st.query_params.pop("room", None)
        if st.button("Back to Online Lobby"):
            st.rerun()
        return

    token = st.session_state["player_token"]
    my_role = room.role_for(token)

    # Top room info & share strip
    role_desc = (
        f"<b>{ROLE_NAMES[my_role]} ({my_role})</b>"
        if my_role in ("G", "C")
        else "<b>Spectator</b>"
    )
    seat_g = (
        f"✅ {html.escape(room.player_names['G'])}"
        if room.players["G"]
        else "⏳ Open"
    )
    seat_c = (
        f"✅ {html.escape(room.player_names['C'])}"
        if room.players["C"]
        else "⏳ Waiting..."
    )

    info_left, info_right = st.columns([1.4, 1], gap="medium")
    with info_left:
        st.markdown(
            f"""
            <div class="naval-card">
                <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:0.6rem;">
                    <div>
                        <span style="font-size:0.8rem; text-transform:uppercase; opacity:0.8;">Room Code</span><br/>
                        <span class="room-badge">{room.code}</span>
                    </div>
                    <div style="font-size:0.9rem;">
                        <div><b>Round #{room.round_number}</b> • You are {role_desc}</div>
                        <div>⭐ General (G): {seat_g} &nbsp;|&nbsp; ⚓ Captain (C): {seat_c}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with info_right:
        st.markdown("**🔗 Share with a friend:** append this to your app URL")
        st.code(f"?room={room.code}", language="text")

    def on_fire(r: int, c: int) -> None:
        ok, msg = manager.make_move(room.code, token, r, c)
        if not ok:
            st.toast(msg, icon="⚠️")
        st.rerun(scope="fragment")

    left, right = st.columns([1.45, 1], gap="large")
    with left:
        render_turn_banner(
            room.game,
            general_label=f"{room.player_names['G']} (G)",
            captain_label=f"{room.player_names['C']} (C)",
            viewer_role=my_role,
            waiting_for_opponent=not room.is_ready,
        )
        st.write("")
        can_fire = (
            room.is_ready
            and my_role in ("G", "C")
            and not room.game.game_over
            and room.game.current_turn == my_role
        )
        render_board(
            room.game,
            can_interact=can_fire,
            key_prefix=f"room_{room.code}_r{room.round_number}",
            on_fire=on_fire,
        )

        btn_c1, btn_c2, btn_c3 = st.columns(3)
        with btn_c1:
            if st.button(
                "🔄 Rematch",
                disabled=(my_role not in ("G", "C")),
                width="stretch",
            ):
                ok, msg = manager.reset_game(room.code, token)
                if not ok:
                    st.toast(msg, icon="⚠️")
                st.rerun(scope="fragment")
        with btn_c2:
            if st.button("📡 Sync Now", width="stretch"):
                st.rerun(scope="fragment")
        with btn_c3:
            if st.button("🚪 Leave Room", width="stretch"):
                manager.leave_room(room.code, token)
                st.session_state["active_room_code"] = None
                st.query_params.pop("room", None)
                st.rerun()

    with right:
        render_scoreboard_and_log(
            room.game,
            general_label=f"{room.player_names['G']} (G)",
            captain_label=f"{room.player_names['C']} (C)",
        )


def render_online_mode() -> None:
    manager = get_room_manager()
    notice = st.session_state.pop("room_notice", None)
    if notice:
        level, text = notice
        if level == "success":
            st.success(text)
        else:
            st.warning(text)

    room_code = st.session_state.get("active_room_code")
    if room_code and manager.get_room(room_code) is not None:
        render_online_room_live(room_code)
    else:
        st.session_state["active_room_code"] = None
        render_online_lobby(manager)


def main() -> None:
    st.set_page_config(
        page_title="Battleship Game — General vs Captain",
        page_icon="⚓",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    init_session_state()
    selected_mode = render_sidebar()
    inject_css(st.session_state["theme"])
    render_hero()

    if selected_mode == "Solo vs AI":
        render_solo_mode()
    elif selected_mode == "Local 2-Player":
        render_local_mode()
    else:
        render_online_mode()


if __name__ == "__main__":
    main()
