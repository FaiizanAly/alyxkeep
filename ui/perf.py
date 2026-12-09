"""Performance utilities: async thumbnail loading with LRU cache and smooth scrolling."""

from __future__ import annotations

import platform
import queue
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

import customtkinter as ctk
from PIL import Image, ImageOps

JPEG_EXTS = {".jpg", ".jpeg"}


def bind_smooth_mousewheel(scrollable: ctk.CTkScrollableFrame) -> None:
    """Bind snappy Windows mouse-wheel scrolling (4 units per notch) to a CTkScrollableFrame."""
    if platform.system() != "Windows":
        return

    canvas = getattr(scrollable, "_parent_canvas", None)
    if canvas is None:
        return

    def _scroll(event: Any) -> str | None:
        if not scrollable.winfo_exists():
            return None
        if canvas.yview() != (0.0, 1.0):
            units = int(-1 * (event.delta / 120)) * 4
            if units == 0 and event.delta != 0:
                units = -4 if event.delta > 0 else 4
            canvas.yview_scroll(units, "units")
        return "break"

    canvas.bind("<MouseWheel>", _scroll, add="+")

    def _fast_mouse_wheel_all(event: Any) -> None:
        if not scrollable.winfo_exists():
            return
        if scrollable._check_if_valid_scroll(event.widget):
            if getattr(scrollable, "_shift_pressed", False):
                if canvas.xview() != (0.0, 1.0):
                    units = int(-1 * (event.delta / 120)) * 4
                    canvas.xview_scroll(units, "units")
            else:
                if canvas.yview() != (0.0, 1.0):
                    units = int(-1 * (event.delta / 120)) * 4
                    if units == 0 and event.delta != 0:
                        units = -4 if event.delta > 0 else 4
                    canvas.yview_scroll(units, "units")

    scrollable._mouse_wheel_all = _fast_mouse_wheel_all  # type: ignore[method-assign]


def attach_tooltip(widget: Any, text: str, delay_ms: int = 350) -> None:
    """Attach a lightweight, delayed hover tooltip to any Tkinter/CustomTkinter widget."""
    import tkinter as tk

    state: dict[str, Any] = {"job": None, "tip": None}

    def _hide(_event: Any = None) -> None:
        if state["job"] is not None:
            try:
                widget.after_cancel(state["job"])
            except Exception:  # noqa: BLE001
                pass
            state["job"] = None
        if state["tip"] is not None:
            try:
                state["tip"].destroy()
            except Exception:  # noqa: BLE001
                pass
            state["tip"] = None

    def _show() -> None:
        state["job"] = None
        if not widget.winfo_exists():
            return
        x = widget.winfo_rootx() + 12
        y = widget.winfo_rooty() + widget.winfo_height() + 4
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{x}+{y}")
        tip.configure(bg="#1D1D1F")
        lbl = tk.Label(
            tip,
            text=text,
            bg="#1D1D1F",
            fg="#FFFFFF",
            font=("Segoe UI", 9),
            padx=8,
            pady=4,
            justify="left",
        )
        lbl.pack()
        state["tip"] = tip

    def _on_enter(_event: Any) -> None:
        _hide()
        state["job"] = widget.after(delay_ms, _show)

    widget.bind("<Enter>", _on_enter, add="+")
    widget.bind("<Leave>", _hide, add="+")
    widget.bind("<Destroy>", _hide, add="+")


class AsyncThumbnailManager:
    """Background Pillow thumbnail decoder/resizer with an in-memory LRU CTkImage cache."""

    def __init__(self, host: ctk.CTkBaseClass, max_cache_size: int = 300) -> None:
        self._host = host
        self._max_cache_size = max_cache_size
        self._cache: OrderedDict[tuple[str, int], ctk.CTkImage] = OrderedDict()
        self._generation = 0
        self._pending_count = 0
        self._poll_scheduled = False
        self._stop_event = threading.Event()
        self._req_queue: queue.Queue[tuple[int, Path, int, ctk.CTkLabel] | None] = queue.Queue()
        self._res_queue: queue.Queue[tuple[int, tuple[str, int], Image.Image, int, ctk.CTkLabel]] = (
            queue.Queue()
        )
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    def reset_generation(self) -> None:
        """Invalidate in-flight thumbnail requests (e.g., on page switch or re-render)."""
        self._generation += 1
        self._pending_count = 0
        while True:
            try:
                self._req_queue.get_nowait()
            except queue.Empty:
                break
        while True:
            try:
                self._res_queue.get_nowait()
            except queue.Empty:
                break

    def request_thumbnail(self, label: ctk.CTkLabel, path: Path, size: int) -> None:
        """Apply a cached CTkImage immediately or decode it asynchronously."""
        key = (str(path), size)
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            label.configure(image=cached, text="", fg_color="transparent")
            return

        self._pending_count += 1
        self._req_queue.put((self._generation, path, size, label))
        self._schedule_poll()

    def _schedule_poll(self) -> None:
        if not self._poll_scheduled and not self._stop_event.is_set() and self._host.winfo_exists():
            self._poll_scheduled = True
            self._host.after(20, self._poll_results)

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                item = self._req_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break

            req_gen, path, size, label = item
            if req_gen != self._generation or self._stop_event.is_set():
                continue

            pil_img = self._decode_thumbnail(path, size)
            if pil_img is not None and req_gen == self._generation and not self._stop_event.is_set():
                self._res_queue.put((req_gen, (str(path), size), pil_img, size, label))

    @staticmethod
    def _decode_thumbnail(path: Path, size: int) -> Image.Image | None:
        try:
            with Image.open(path) as img:
                if path.suffix.lower() in JPEG_EXTS:
                    img.draft("RGB", (size * 2, size * 2))
                img = ImageOps.exif_transpose(img)
                img.thumbnail((size, size), Image.Resampling.BILINEAR)
                return img.copy()
        except Exception:  # noqa: BLE001
            return None

    def _poll_results(self) -> None:
        self._poll_scheduled = False
        if self._stop_event.is_set() or not self._host.winfo_exists():
            return

        processed = 0
        while processed < 10:
            try:
                req_gen, key, pil_img, size, label = self._res_queue.get_nowait()
            except queue.Empty:
                break

            processed += 1
            if req_gen != self._generation:
                continue

            ctk_img = ctk.CTkImage(light_image=pil_img, size=(size, size))
            self._cache[key] = ctk_img
            self._cache.move_to_end(key)
            while len(self._cache) > self._max_cache_size:
                self._cache.popitem(last=False)

            if label.winfo_exists():
                label.configure(image=ctk_img, text="", fg_color="transparent")

        if not self._res_queue.empty() or not self._req_queue.empty():
            self._schedule_poll()

    def shutdown(self) -> None:
        """Stop the background worker thread and clear cached images."""
        self._stop_event.set()
        self.reset_generation()
        self._req_queue.put(None)
        self._cache.clear()
