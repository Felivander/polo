"""
Polo — Entry Point
Wires together: Observer  →  Memory  →  Suggester  →  PoloWindow
Async loop runs in a background thread; tkinter lives on the main thread.
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Optional
from plyer import notification

import config
from ui.window import PoloWindow
from core.observer import Observer, ObserverEvent
from core.memory import Memory
from core.vision import describe_screen
from core.suggester import generate_suggestion


# ──────────────────────────────────────────────────────────────────────────────


class PoloController:
    """
    Coordinates the background async loop with the tkinter main thread.
    """

    def __init__(self, window: PoloWindow) -> None:
        self._window   = window
        self._memory   = Memory()
        self._queue: asyncio.Queue[ObserverEvent] = asyncio.Queue()
        self._observer = Observer(self._queue)
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        # Suggestion timer
        self._last_suggestion_time = time.monotonic() - 999   # trigger soon

    # ── Async tasks ───────────────────────────────────────────────────────────

    async def _process_events(self) -> None:
        """Consume observer events, run vision, store in memory."""
        while True:
            try:
                event: ObserverEvent = await asyncio.wait_for(
                    self._queue.get(), timeout=1.0
                )
            except asyncio.TimeoutError:
                continue

            # Phase 1: vision is a stub
            activity = await describe_screen(event.screenshot)

            self._memory.record(event.app_name, activity)

            if config.DEV_MODE:
                print(f"[Controller] Recorded: {event.app_name} — {activity}")

            # Update status label (thread-safe)
            status = f"{event.app_name} · {activity[:30]}" if config.DEV_MODE else "observando…"
            self._window.schedule_from_thread(
                lambda s=status: self._window.set_status(s)
            )

    async def _suggestion_loop(self) -> None:
        """Fire a suggestion every SUGGEST_INTERVAL (or DEV interval) seconds."""
        interval = (
            config.SUGGEST_INTERVAL_DEV
            if config.DEV_MODE
            else config.SUGGEST_INTERVAL
        )

        while True:
            await asyncio.sleep(interval)

            # Rich context from Phase 5 memory
            context = self._memory.get_context()

            suggestion = await generate_suggestion(context)

            if config.DEV_MODE:
                print(f"[Controller] Suggestion: {suggestion}")

            # Push to UI on tkinter thread
            self._window.schedule_from_thread(
                lambda s=suggestion: self._window.show_suggestion(s)
            )

            # Optional: System notification (toast)
            # We send a toast if the suggestion is long enough or if the user is in production
            try:
                notification.notify(
                    title="Polo ✦",
                    message=suggestion,
                    app_name="Polo",
                    timeout=5
                )
            except Exception as e:
                if config.DEV_MODE:
                    print(f"[Controller] Notification error: {e}")

    async def _run(self) -> None:
        await asyncio.gather(
            self._observer.start(),
            self._process_events(),
            self._suggestion_loop(),
        )

    # ── Thread bootstrap ──────────────────────────────────────────────────────

    def start_background(self) -> None:
        """Start the asyncio loop in a daemon thread."""

        def _thread():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            try:
                self._loop.run_until_complete(self._run())
            except Exception as e:
                print(f"[Controller] Background loop error: {e}")

        t = threading.Thread(target=_thread, daemon=True, name="polo-async")
        t.start()
        print("[Controller] Background loop started in thread:", t.name)

    def stop(self) -> None:
        self._observer.stop()
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)


# ──────────────────────────────────────────────────────────────────────────────


def _check_ollama() -> None:
    """
    Warn if Ollama is not reachable. Non-blocking — just prints a notice.
    Phase 1 doesn't need Ollama, but good to know for Phase 2 readiness.
    """
    import urllib.request
    try:
        urllib.request.urlopen(
            f"{config.OLLAMA_HOST}/api/tags", timeout=2
        )
        print("[Startup] ✓ Ollama reachable")
    except Exception:
        print(
            "[Startup] ⚠  Ollama not reachable at "
            f"{config.OLLAMA_HOST} — Vision/LLM features will be unavailable. "
            "Run: ollama serve"
        )


def main() -> None:
    print("=" * 50)
    print("  ✦ Polo — AI Desktop Companion")
    print("=" * 50)

    if config.DEV_MODE:
        print("[Config] DEV_MODE=True — suggestion interval:", config.SUGGEST_INTERVAL_DEV, "s")
        _check_ollama()

    window     = PoloWindow()
    controller = PoloController(window)

    # Wire the 💬 button (Phase 1: just prints)
    def on_detail(text: str):
        print(f"[Detail requested] {text}")

    window.on_detail_requested = on_detail

    window.on_detail_requested = on_detail

    # Setup tray icon
    window.setup_tray()

    # Start the async background loop
    controller.start_background()

    # tkinter must run on the main thread
    try:
        window.mainloop()
    finally:
        controller.stop()
        print("[Polo] Goodbye ✦")


if __name__ == "__main__":
    main()
