"""Entry point for alyxkeep."""

from __future__ import annotations

import ctypes
import platform

from ui.app import AlyxkeepApp


def _set_windows_app_id() -> None:
    """Set explicit AppUserModelID so Windows taskbar uses the custom app icon."""
    if platform.system() != "Windows":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("alyxfai.alyxkeep.app.1")
    except Exception:  # noqa: BLE001
        pass


def main() -> None:
    """Launch the alyxkeep desktop application."""
    _set_windows_app_id()
    app = AlyxkeepApp()
    app.mainloop()


if __name__ == "__main__":
    main()
