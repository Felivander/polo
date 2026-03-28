"""
Polo — Central Configuration
All tunable constants live here. No magic numbers anywhere else.
"""

import os
from pathlib import Path

# ─── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR    = Path(__file__).parent
DATA_DIR    = BASE_DIR / "data"
DB_PATH     = DATA_DIR / "polo.db"
CHROMA_PATH = DATA_DIR / "chroma"

DATA_DIR.mkdir(exist_ok=True)

# ─── Observer ─────────────────────────────────────────────────────────────────
OBSERVE_INTERVAL = 5        # seconds between screenshots
IDLE_THRESHOLD   = 3.0      # seconds of keyboard silence → user is "idle"

# ─── Suggester ────────────────────────────────────────────────────────────────
SUGGEST_INTERVAL     = 600  # 10 minutes between suggestions (production)
SUGGEST_INTERVAL_DEV = 30   # 30 seconds in dev mode

# ─── Models (Ollama) ──────────────────────────────────────────────────────────
OLLAMA_HOST      = "http://localhost:11434"
MOONDREAM_MODEL  = "moondream"
LLAMA_MODEL      = "llama3.2:3b"
EMBED_MODEL      = "all-MiniLM-L6-v2"

# ─── Window ───────────────────────────────────────────────────────────────────
WINDOW_W        = 320
WINDOW_H        = 180
WINDOW_MARGIN   = 20        # px from screen edges
WINDOW_ALPHA    = 0.92      # overall window opacity (0.0–1.0)
FADE_STEPS      = 20        # animation frames for fade-in
FADE_DELAY_MS   = 18        # ms between fade frames ≈ 55 fps

# ─── Dev mode ─────────────────────────────────────────────────────────────────
DEV_MODE = True             # set False for production
# When True:
#   • suggestion interval → SUGGEST_INTERVAL_DEV
#   • verbose console logging
#   • observer prints every capture
