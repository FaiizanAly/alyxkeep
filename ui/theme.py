"""Apple-inspired Light Mode theme constants and font helpers for alyxkeep."""

from __future__ import annotations

import platform

BG_MAIN = "#FFFFFF"
BG_CARD = "#F5F5F7"
BG_HOVER = "#EAEAEF"
TEXT_PRIMARY = "#1D1D1F"
TEXT_SECONDARY = "#6E6E73"
ACCENT = "#0071E3"
ACCENT_HOVER = "#005BB5"
ACCENT_SOFT = "#E8F2FC"
DANGER = "#FF3B30"
DANGER_HOVER = "#D93025"
DANGER_SOFT = "#FDECEC"
SUCCESS = "#34C759"
SUCCESS_HOVER = "#28A745"
SUCCESS_SOFT = "#EAF9EE"
BORDER = "#D2D2D7"


def get_font_family() -> str:
    """Return Segoe UI on Windows with clean cross-platform fallbacks."""
    system = platform.system()
    if system == "Windows":
        return "Segoe UI"
    if system == "Darwin":
        return "SF Pro Text"
    return "DejaVu Sans"


FONT_FAMILY = get_font_family()


def font(size: int = 13, weight: str = "normal") -> tuple[str, int, str]:
    """Return a CustomTkinter-compatible font tuple."""
    return (FONT_FAMILY, size, weight)
