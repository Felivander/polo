"""
Polo — Floating UI Window
320×180 px · Always-on-top · Bottom-right corner · Draggable
Two states:
  • SLEEPING   — small pulsing logo, no suggestion
  • ACTIVE     — suggestion text + ✕ dismiss + 💬 detail buttons
"""

from __future__ import annotations

import tkinter as tk
import customtkinter as ctk
from typing import Callable, Optional
import os
import threading
from PIL import Image, ImageDraw

import config

# ── Palette ───────────────────────────────────────────────────────────────────
TRANS_COLOR    = "#010101"          # Transparency key for Windows
BG_COLOR       = "#0f0f1a"
BG_COLOR_CARD  = "#1a1a2e"
ACCENT_COLOR   = "#7c6af7"          # soft violet
ACCENT_DARK    = "#5a4fd6"
TEXT_COLOR     = "#e8e8f0"
SUBTEXT_COLOR  = "#8888aa"
DISMISS_BG     = "#2a2a3e"
DISMISS_HOVER  = "#3a3a50"
DETAIL_BG      = "#7c6af7"
DETAIL_HOVER   = "#9a8df9"

# ── Geometry ──────────────────────────────────────────────────────────────────
W = config.WINDOW_W        # 320
H = config.WINDOW_H        # 180
M = config.WINDOW_MARGIN   # 20


class PoloWindow:
    """
    Main Polo floating window.

    Public API:
        show_suggestion(text)  — fade in a new suggestion
        dismiss()              — fade out + revert to sleeping state
        set_status(msg)        — small dim status line (dev mode)
        on_detail_requested    — set to a callback(text) for the 💬 button
    """

    on_detail_requested: Optional[Callable[[str], None]] = None

    def __init__(self) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self._root = ctk.CTk()
        self._root.title("Polo")
        self._root.resizable(False, False)
        self._root.overrideredirect(True)          # no title bar
        self._root.attributes("-topmost", True)    # always on top
        self._root.attributes("-alpha", 0.0)       # start invisible (fade in)
        
        # UI Fix: Sharp corners
        # Set a transparency key color and make the root background match it.
        # This makes the "black edges" around rounded frames transparent on Windows.
        if os.name == "nt":
            self._root.attributes("-transparentcolor", TRANS_COLOR)
            self._root.configure(fg_color=TRANS_COLOR)
        else:
            self._root.configure(fg_color=BG_COLOR)

        self._current_suggestion: Optional[str] = None
        self._is_sleeping: bool = True
        self._drag_x: int = 0
        self._drag_y: int = 0

        self._build_ui()
        self._position_window()
        self._bind_drag()

        # Fade the window in at startup
        self._fade_to(config.WINDOW_ALPHA)

        # Start the sleeping pulse animation
        self._pulse_up = True
        self._pulse_animation()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        """Construct all widget layers."""

        # ── Outer container ───────────────────────────────────────────────────
        self._frame = ctk.CTkFrame(
            self._root,
            width=W, height=H,
            corner_radius=16,
            fg_color=BG_COLOR_CARD,
            border_width=1,
            border_color="#2a2a40",
        )
        self._frame.place(x=0, y=0)
        self._frame.pack_propagate(False)

        # ── Top bar (drag handle + close) ─────────────────────────────────────
        top_bar = ctk.CTkFrame(self._frame, fg_color="transparent", height=28)
        top_bar.pack(fill="x", padx=10, pady=(8, 0))

        # Logo / title
        self._logo_label = ctk.CTkLabel(
            top_bar,
            text="✦ Polo",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=ACCENT_COLOR,
        )
        self._logo_label.pack(side="left")

        # Status dot (small dim text for dev mode)
        self._status_label = ctk.CTkLabel(
            top_bar,
            text="observing…",
            font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color=SUBTEXT_COLOR,
        )
        self._status_label.pack(side="left", padx=(6, 0))

        # Close button (quits app)
        close_btn = ctk.CTkButton(
            top_bar,
            text="✕",
            width=22, height=22,
            corner_radius=6,
            fg_color=DISMISS_BG,
            hover_color=DISMISS_HOVER,
            text_color=TEXT_COLOR,
            font=ctk.CTkFont(size=10),
            command=self._quit,
        )
        close_btn.pack(side="right")

        # Settings button (cog)
        settings_btn = ctk.CTkButton(
            top_bar,
            text="⚙️",
            width=22, height=22,
            corner_radius=6,
            fg_color="transparent",
            hover_color=DISMISS_HOVER,
            text_color=SUBTEXT_COLOR,
            font=ctk.CTkFont(size=14),
            command=self._open_settings,
        )
        settings_btn.pack(side="right", padx=(0, 4))

        # ── Divider ───────────────────────────────────────────────────────────
        div = ctk.CTkFrame(self._frame, height=1, fg_color="#2a2a40")
        div.pack(fill="x", padx=10, pady=(6, 0))

        # ── Content area ──────────────────────────────────────────────────────
        self._content = ctk.CTkFrame(self._frame, fg_color="transparent")
        self._content.pack(fill="both", expand=True, padx=12, pady=(8, 8))

        # ── Sleeping view (logo pulse) ─────────────────────────────────────────
        self._sleep_frame = ctk.CTkFrame(self._content, fg_color="transparent")
        self._sleep_frame.place(relx=0.5, rely=0.5, anchor="center")

        self._sleep_icon = ctk.CTkLabel(
            self._sleep_frame,
            text="✦",
            font=ctk.CTkFont(family="Segoe UI", size=28),
            text_color=ACCENT_COLOR,
        )
        self._sleep_icon.pack()

        self._sleep_sub = ctk.CTkLabel(
            self._sleep_frame,
            text="observando…",
            font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color=SUBTEXT_COLOR,
        )
        self._sleep_sub.pack(pady=(2, 0))

        # ── Active view (suggestion) ───────────────────────────────────────────
        self._active_frame = ctk.CTkFrame(self._content, fg_color="transparent")
        # (not placed yet — shown by show_suggestion)

        self._suggestion_label = ctk.CTkLabel(
            self._active_frame,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=TEXT_COLOR,
            wraplength=W - 40,
            justify="left",
        )
        self._suggestion_label.pack(anchor="w", pady=(0, 10))

        # ── Action buttons ────────────────────────────────────────────────────
        btn_row = ctk.CTkFrame(self._active_frame, fg_color="transparent")
        btn_row.pack(anchor="w")

        self._dismiss_btn = ctk.CTkButton(
            btn_row,
            text="✕ Descartar",
            width=100, height=28,
            corner_radius=8,
            fg_color=DISMISS_BG,
            hover_color=DISMISS_HOVER,
            text_color=TEXT_COLOR,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self.dismiss,
        )
        self._dismiss_btn.pack(side="left", padx=(0, 8))

        self._detail_btn = ctk.CTkButton(
            btn_row,
            text="💬 Más info",
            width=100, height=28,
            corner_radius=8,
            fg_color=DETAIL_BG,
            hover_color=DETAIL_HOVER,
            text_color="#ffffff",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            command=self._on_detail,
        )
        self._detail_btn.pack(side="left")

    # ── Drag ──────────────────────────────────────────────────────────────────

    def _bind_drag(self) -> None:
        for widget in (self._root, self._frame):
            widget.bind("<ButtonPress-1>",   self._drag_start)
            widget.bind("<B1-Motion>",       self._drag_move)

    def _drag_start(self, event: tk.Event) -> None:
        self._drag_x = event.x_root - self._root.winfo_x()
        self._drag_y = event.y_root - self._root.winfo_y()

    def _drag_move(self, event: tk.Event) -> None:
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self._root.geometry(f"+{x}+{y}")

    # ── Position ──────────────────────────────────────────────────────────────

    def _position_window(self) -> None:
        sw = self._root.winfo_screenwidth()
        sh = self._root.winfo_screenheight()
        x  = sw - W - M
        y  = sh - H - M - 48   # 48px above taskbar
        self._root.geometry(f"{W}x{H}+{x}+{y}")

    # ── Alpha fade helpers ────────────────────────────────────────────────────

    def _fade_to(self, target_alpha: float, step: int = 0) -> None:
        current = self._root.attributes("-alpha")
        delta   = (target_alpha - current) / max(config.FADE_STEPS - step, 1)
        new_val = current + delta

        if abs(new_val - target_alpha) < 0.02:
            self._root.attributes("-alpha", target_alpha)
            return

        self._root.attributes("-alpha", new_val)
        self._root.after(
            config.FADE_DELAY_MS,
            lambda: self._fade_to(target_alpha, step + 1),
        )

    # ── Sleeping pulse ────────────────────────────────────────────────────────

    def _pulse_animation(self) -> None:
        if not self._is_sleeping:
            return
        colors = [
            "#7c6af7", "#8a78f8", "#9886f9", "#a694fa",
            "#9886f9", "#8a78f8", "#7c6af7", "#6a58e5",
            "#5a4fd6", "#6a58e5",
        ]
        if not hasattr(self, "_pulse_step"):
            self._pulse_step = 0
        color = colors[self._pulse_step % len(colors)]
        self._sleep_icon.configure(text_color=color)
        self._pulse_step += 1
        self._root.after(120, self._pulse_animation)

    # ── State transitions ──────────────────────────────────────────────────────

    def show_suggestion(self, text: str) -> None:
        """Switch from sleeping → active state with a fade-in suggestion."""
        self._current_suggestion = text
        self._is_sleeping = False

        # Hide sleeping view, show active
        self._sleep_frame.place_forget()
        self._suggestion_label.configure(text=text)
        self._active_frame.place(relx=0, rely=0.08, anchor="nw")

        # Lift window alpha in case it was dimmed
        self._fade_to(config.WINDOW_ALPHA)

    def dismiss(self) -> None:
        """Dismiss suggestion and return to sleeping state."""
        self._current_suggestion = None
        self._is_sleeping = True

        self._active_frame.place_forget()
        self._sleep_frame.place(relx=0.5, rely=0.5, anchor="center")
        self._pulse_step = 0
        self._pulse_animation()

    def set_status(self, msg: str) -> None:
        """Update the small status label in the top bar."""
        self._status_label.configure(text=msg)

    # ── Detail button ─────────────────────────────────────────────────────────

    def _on_detail(self) -> None:
        if self.on_detail_requested and self._current_suggestion:
            self.on_detail_requested(self._current_suggestion)
        else:
            self._open_detail_popup()

    def _open_detail_popup(self) -> None:
        """Phase 1 fallback: simple info popup."""
        popup = ctk.CTkToplevel(self._root)
        popup.title("Polo — Detalle")
        popup.geometry("400x200")
        popup.attributes("-topmost", True)
        popup.configure(fg_color=BG_COLOR_CARD)

        ctk.CTkLabel(
            popup,
            text=self._current_suggestion or "Sin sugerencia activa.",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=TEXT_COLOR,
            wraplength=370,
            justify="left",
        ).pack(padx=20, pady=30)

        ctk.CTkButton(
            popup,
            text="Cerrar",
            command=popup.destroy,
            fg_color=DISMISS_BG,
            hover_color=DISMISS_HOVER,
        ).pack(pady=(0, 20))

    # ── Settings Window ───────────────────────────────────────────────────────

    def _open_settings(self) -> None:
        """Open the Polo settings panel."""
        PoloSettings(self._root)

    # ── Tray Icon ─────────────────────────────────────────────────────────────

    def setup_tray(self) -> None:
        """Initialize the pystray icon in a background thread."""
        try:
            import pystray
            from pystray import MenuItem as item

            # Generate a simple '✦' icon for the tray
            image = self._get_tray_icon()
            
            menu = (
                item('Show Polo', self._show_from_tray, default=True),
                item('Hide Polo', self._hide_to_tray),
                item('Settings', self._open_settings),
                item('Quit', self._quit)
            )
            
            self._tray_icon = pystray.Icon("polo", image, "Polo", menu)
            threading.Thread(target=self._tray_icon.run, daemon=True).start()
            
        except Exception as e:
            print(f"[UI] Tray icon failed: {e}")

    def _get_tray_icon(self) -> Image.Image:
        """Create a simple 64x64 icon for the system tray."""
        img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        # Draw a simple violet star/diamond
        d.polygon([(32, 10), (45, 32), (32, 54), (19, 32)], fill="#7c6af7")
        return img

    def _show_from_tray(self) -> None:
        self._root.after(0, lambda: self._root.deiconify())
        self._root.after(0, lambda: self._fade_to(config.WINDOW_ALPHA))

    def _hide_to_tray(self) -> None:
        self._root.after(0, lambda: self._root.withdraw())

    # ── App lifecycle ─────────────────────────────────────────────────────────

    def _quit(self) -> None:
        if hasattr(self, '_tray_icon'):
            self._tray_icon.stop()
        self._root.destroy()

    def mainloop(self) -> None:
        self._root.mainloop()

    def after(self, ms: int, func) -> None:
        """Proxy to tkinter's after — lets main.py schedule UI updates."""
        self._root.after(ms, func)

    def schedule_from_thread(self, func) -> None:
        """Thread-safe: schedule a callable on the tkinter event loop."""
        self._root.after(0, func)


class PoloSettings(ctk.CTkToplevel):
    """
    Settings panel for Polo configuration.
    """
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.title("Polo — Configuración")
        self.geometry("400x320")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(fg_color="#1a1a2e")
        
        self.parent = parent
        self._build_ui()
        
    def _build_ui(self) -> None:
        ctk.CTkLabel(
            self, 
            text="✦ Configuración de Polo", 
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#7c6af7"
        ).pack(pady=(20, 10))
        
        # ── Toggle DEV_MODE ───────────────────────────────────────────────────
        dev_frame = ctk.CTkFrame(self, fg_color="transparent")
        dev_frame.pack(fill="x", padx=30, pady=10)
        
        ctk.CTkLabel(dev_frame, text="Modo Desarrollador (Logs + Test)").pack(side="left")
        self.dev_switch = ctk.CTkSwitch(
            dev_frame, text="", 
            command=self._toggle_dev
        )
        self.dev_switch.pack(side="right")
        if config.DEV_MODE: self.dev_switch.select()
        
        # ── Suggestion Interval ───────────────────────────────────────────────
        int_frame = ctk.CTkFrame(self, fg_color="transparent")
        int_frame.pack(fill="x", padx=30, pady=10)
        
        ctk.CTkLabel(int_frame, text="Intervalo sugerencias (min)").pack(side="left")
        self.interval_slider = ctk.CTkSlider(
            int_frame, from_=1, to=60, number_of_steps=59,
            command=self._update_interval_label
        )
        self.interval_slider.pack(side="right", padx=(10, 0))
        
        val = config.SUGGEST_INTERVAL_DEV if config.DEV_MODE else config.SUGGEST_INTERVAL
        self.interval_slider.set(val / 60)
        
        self.val_label = ctk.CTkLabel(self, text=f"{int(self.interval_slider.get())} minutos")
        self.val_label.pack()
        
        # ── Footer ────────────────────────────────────────────────────────────
        btn = ctk.CTkButton(
            self, text="Guardar y Cerrar", 
            fg_color="#7c6af7", hover_color="#9a8df9",
            command=self.destroy
        )
        btn.pack(pady=30)

    def _toggle_dev(self) -> None:
        config.DEV_MODE = bool(self.dev_switch.get())
        print(f"[Settings] DEV_MODE: {config.DEV_MODE}")

    def _update_interval_label(self, val: float) -> None:
        mins = int(val)
        self.val_label.configure(text=f"{mins} minutos")
        if config.DEV_MODE:
            config.SUGGEST_INTERVAL_DEV = mins * 60
        else:
            config.SUGGEST_INTERVAL = mins * 60
