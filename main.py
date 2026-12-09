"""Entry point for alyxkeep."""

from __future__ import annotations

from ui.app import AlyxkeepApp


def main() -> None:
    """Launch the alyxkeep desktop application."""
    app = AlyxkeepApp()
    app.mainloop()


if __name__ == "__main__":
    main()
