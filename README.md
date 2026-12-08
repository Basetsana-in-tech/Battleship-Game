# Battleship — Captain vs. General (Python + Streamlit Web Edition)

A full Python web adaptation of the 2023 PyQt5 Battleship assignment (`final_system_beta.py`), built with **Streamlit** for easy deployment on **Streamlit Community Cloud**.

## What Was Preserved from the 2023 Game
- **Exact 6×6 Shared-Board Rules (`0–5, 0–5`):** **Captain (`C`)** and **General (`G`)** take turns firing on the same hidden fleet (Battleship 4, Cruiser 3, Destroyer 2, Submarine 1 — 10 total ship cells).
- **Hit & Miss Markers:** Hits add `+1` point and mark uppercase **`C`** / **`G`**; misses mark lowercase **`c`** / **`g`** — with an optional **2023 Icons** toggle to render the original `c_upper.png`, `c_lower.png`, `g_upper.png`, and `g_lower.png` assets.
- **Background Color Themes:** Honors the original `#419399` Ocean Teal default alongside Rose Coral (Pink) and Battleship Gray.
- **Server Message Log & Wire Protocol:** Live combat log with an optional **Wire Log** toggle revealing the original 2023 protocol strings (`new game`, `valid move,C,x,y,cap,gen`, `invalid move`, `game over`, `play again`, `exit game`).
- **Field Manual & Play Again Prompt:** Brings the original stubbed `Manual` button and `Do You Want To Play Again?` dialog to the web.

## Two-Player Modes
1. **Local 2-Player (Same Screen):** Play immediately on one device with Captain (`C`) and General (`G`) alternating clicks.
2. **Online 2-Player Room:** Create a 4-character room code as **Captain (`C`)** and share the code (or `?room=CODE` URL) so Player 2 can join as **General (`G`)** from another browser or device, synced automatically every ~1.2 seconds.

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Run Tests
```bash
pytest
```

## Deploy to Streamlit Community Cloud
1. Push this folder (`battleship-streamlit`) to a GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io), select the repository, and set the main file path to `app.py`.
3. Click **Deploy** — Streamlit Cloud will install `requirements.txt` and host the live 2-player app automatically.
