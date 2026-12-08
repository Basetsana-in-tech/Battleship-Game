# ⚓ Battleship Game — General vs Captain

An interactive **6×6 Battleship** web application built with **Streamlit**, evolved from the original PyQt5 **General (`G`) vs Captain (`C`)** naval combat assignment (`legacy/final_system_beta.py`).

## ✨ Features

- **Solo vs AI**: Play as General (`G`) against Captain AI (`C`) with **Ensign** (random) and **Admiral** (Hunt & Target) difficulty levels.
- **Local 2-Player (Pass & Play)**: Two commanders share one screen and alternate turns.
- **Online 2-Player Room (`?room=XXXX`)**:
  - Create a room to receive a 4-character **Room Code** (e.g. `K7M4`).
  - Share your deployed link with `?room=XXXX` appended so a friend joins straight into the open seat!
  - Live auto-sync every 2 seconds, turn locking, live battle feed, spectator mode, and one-click rematches.
- **Classic Rules & Themes**:
  - Hidden 4-ship fleet on a shared 6×6 grid (Battleship 4, Cruiser 3, Destroyer 2, Submarine 1 = 10 target cells).
  - Hits score `+1` and mark **UPPERCASE** (`G` / `C`); misses mark **lowercase** (`g` / `c`).
  - Four selectable themes including the original `#419399` **Naval Teal**, **Deep Radar**, **Rose Quartz (Pink)**, and **Battleship Gray**.

## 🚀 Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## ☁️ Deploy Live on Streamlit Community Cloud

1. Open [share.streamlit.io](https://share.streamlit.io) → **Create app**
2. **Repository:** `Basetsana-in-tech/Battleship-Game`
3. **Branch:** `main`
4. **Main file path:** `app.py`
5. Click **Deploy** — you'll get a public `.streamlit.app` URL where you can switch to **Online 2-Player Room** and share a Room Code (`?room=XXXX`) with a friend!

## 🧪 Run Tests

```bash
python3 -m unittest discover -s tests -v
```
