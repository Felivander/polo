# ✦ Polo — AI Desktop Companion

> A floating Python companion that watches your screen, learns your patterns,  
> and whispers short friendly tips — all running 100% locally, zero cloud.

---

## Requirements

- Python 3.11+
- [Ollama](https://ollama.ai) (for Phase 2+ — not needed for Phase 1)
- Windows 10/11

---

## Quick Start

### 1. Clone / download the project

```bash
cd polo
```

### 2. Create a virtual environment (recommended)

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run

```bash
python main.py
```

A small floating window appears in the **bottom-right corner** of your screen.  
In DEV_MODE (default: on), a suggestion pops in every **30 seconds** so you can see the animation immediately.

---

## Ollama Setup (Phase 2+)

Install Ollama: https://ollama.ai  
Then pull the required models:

```bash
ollama pull moondream
ollama pull llama3.2:3b
```

Start the server (it usually auto-starts):

```bash
ollama serve
```

---

## Configuration

Edit `config.py` to change behaviour:

| Setting | Default | Description |
|---|---|---|
| `DEV_MODE` | `True` | Short suggestion intervals + verbose logging |
| `OBSERVE_INTERVAL` | `5` s | How often to capture screen |
| `SUGGEST_INTERVAL` | `600` s | Production suggestion interval |
| `SUGGEST_INTERVAL_DEV` | `30` s | Dev mode suggestion interval |
| `IDLE_THRESHOLD` | `3.0` s | Seconds of keyboard silence → considered idle |
| `WINDOW_ALPHA` | `0.92` | Window opacity (0.0–1.0) |

---

## Phase Roadmap

| Phase | Status | Feature |
|-------|--------|---------|
| 1 | ✅ Done | Observer + floating window + hardcoded suggestions |
| 2 | ✅ Done | Moondream2 vision via Ollama |
| 3 | ✅ Done | SQLite activity history |
| 4 | ✅ Done | Llama 3.2:3b suggestion generation |
| 5 | ✅ Done | ChromaDB vector memory + user profile |
| 6 | ✅ Done | UI polish, tray icon, notification toasts |

---

## Architecture

```
main.py
├── PoloController          (asyncio loop in background thread)
│   ├── Observer            (mss screenshot + active-app + keyboard idle)
│   ├── Memory              (in-memory → SQLite → ChromaDB)
│   ├── Vision              (stub → Moondream2)
│   └── Suggester           (hardcoded → Llama 3.2:3b)
└── PoloWindow              (CustomTkinter, main thread)
```

---

## Keyboard Shortcuts *(window focused)*

| Key | Action |
|-----|--------|
| Drag window | Click anywhere on the dark bar and drag |
| ✕ button | Dismiss current suggestion |
| 💬 button | Open detail view |
| App close ✕ | Quit Polo |
