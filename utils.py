"""Resource path resolution and window icon helpers for alyxkeep."""

from __future__ import annotations

import platform
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageTk


def get_resource_path(relative_path: str | Path) -> Path:
    """Resolve an asset path for both source runs and PyInstaller frozen builds."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative_path


def apply_window_icon(window: Any, *, is_root: bool = False) -> None:
    """Apply logo/alyxkeep.ico and logo/alyxkeep_logo.png to a Tk/CTk window."""
    ico_path = get_resource_path(Path("logo") / "alyxkeep.ico")
    png_path = get_resource_path(Path("logo") / "alyxkeep_logo.png")

    def _set_ico() -> None:
        if ico_path.exists() and platform.system() == "Windows":
            try:
                window.iconbitmap(default=str(ico_path)) if is_root else window.iconbitmap(str(ico_path))
            except Exception:  # noqa: BLE001
                pass

    _set_ico()
    # CustomTkinter's CTkToplevel sets its default icon via after(200, ...), so re-apply at 250ms.
    if not is_root:
        window.after(250, _set_ico)

    if png_path.exists():
        try:
            with Image.open(png_path) as img:
                rgba = img.convert("RGBA")
                rgba.thumbnail((64, 64), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(rgba)
            window._alyxkeep_icon_ref = photo
            window.wm_iconphoto(is_root, photo)
        except Exception:  # noqa: BLE001
            pass
