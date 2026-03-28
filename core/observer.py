"""
Polo — Observer
Captures screenshots every OBSERVE_INTERVAL seconds, detects the active
foreground app, and only emits events when the user is keyboard-idle.

Puts ObserverEvent objects into an asyncio.Queue consumed by main.py.
"""

from __future__ import annotations

import asyncio
import time
import ctypes
import ctypes.wintypes
from dataclasses import dataclass
from typing import Optional

import mss
import mss.tools
from PIL import Image

import config

# ── Optional pywin32 import (falls back to ctypes) ────────────────────────────
try:
    import win32process
    import win32gui
    import psutil as _psutil
    _HAS_WIN32 = True
except ImportError:
    import psutil as _psutil
    _HAS_WIN32 = False


# ── Data emitted by the observer ──────────────────────────────────────────────
@dataclass
class ObserverEvent:
    timestamp: float
    app_name: str
    screenshot: Image.Image   # full-resolution PIL image


# ─────────────────────────────────────────────────────────────────────────────


def _get_active_app() -> str:
    """Return the process name of the foreground window (best-effort)."""
    try:
        if _HAS_WIN32:
            hwnd = win32gui.GetForegroundWindow()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = _psutil.Process(pid)
            return proc.name()
        else:
            # Pure-ctypes fallback
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            pid = ctypes.wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            proc = _psutil.Process(pid.value)
            return proc.name()
    except Exception:
        return "unknown"


def _capture_screenshot(sct: mss.base.MSSBase) -> Image.Image:
    """Capture the primary monitor and return as PIL Image."""
    monitor = sct.monitors[1]   # index 1 = primary monitor
    raw = sct.grab(monitor)
    return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")


# ─────────────────────────────────────────────────────────────────────────────

class Observer:
    """
    Background observer loop.

    Usage:
        observer = Observer(queue)
        asyncio.create_task(observer.start())
        observer.stop()
    """

    def __init__(self, queue: asyncio.Queue) -> None:
        self._queue = queue
        self._running = False
        self._last_keystroke: float = 0.0
        self._keyboard_listener = None
        self._setup_keyboard_listener()

    # ── Keyboard idle detection ────────────────────────────────────────────────

    def _setup_keyboard_listener(self) -> None:
        try:
            from pynput import keyboard

            def on_press(_key):
                self._last_keystroke = time.monotonic()

            self._keyboard_listener = keyboard.Listener(on_press=on_press)
            self._keyboard_listener.start()
            if config.DEV_MODE:
                print("[Observer] Keyboard listener started")
        except Exception as e:
            print(f"[Observer] Warning: keyboard listener failed ({e})")

    @property
    def _user_is_idle(self) -> bool:
        """True when user hasn't typed for at least IDLE_THRESHOLD seconds."""
        elapsed = time.monotonic() - self._last_keystroke
        return elapsed >= config.IDLE_THRESHOLD

    # ── Main loop ─────────────────────────────────────────────────────────────

    async def start(self) -> None:
        self._running = True
        print("[Observer] Starting observation loop …")
        with mss.mss() as sct:
            while self._running:
                await asyncio.sleep(config.OBSERVE_INTERVAL)

                if not self._user_is_idle:
                    if config.DEV_MODE:
                        print("[Observer] User is typing — skipping capture")
                    continue

                try:
                    screenshot = _capture_screenshot(sct)
                    app_name   = _get_active_app()

                    event = ObserverEvent(
                        timestamp=time.time(),
                        app_name=app_name,
                        screenshot=screenshot,
                    )
                    await self._queue.put(event)

                    if config.DEV_MODE:
                        print(f"[Observer] Captured — app: {app_name}")

                except Exception as e:
                    print(f"[Observer] Capture error: {e}")

    def stop(self) -> None:
        self._running = False
        if self._keyboard_listener is not None:
            try:
                self._keyboard_listener.stop()
            except Exception:
                pass
        print("[Observer] Stopped")
