"""Settings persistence and formatting utilities for alyxkeep."""

from __future__ import annotations

import json
import os
import platform
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


def get_app_data_dir() -> Path:
    """Return the per-user writable data directory (%APPDATA%/alyxkeep on Windows)."""
    if platform.system() == "Windows":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    else:
        base = Path.home() / ".config"
    return base / "alyxkeep"


APP_DATA_DIR = get_app_data_dir()
DEFAULT_SETTINGS_PATH = APP_DATA_DIR / "settings.json"
DEFAULT_UNDO_LOG_PATH = APP_DATA_DIR / "undo_log.json"


def _to_datetime(value: float | int | datetime) -> datetime:
    """Convert a POSIX timestamp or datetime into a local datetime."""
    if isinstance(value, datetime):
        return value
    return datetime.fromtimestamp(float(value))


def format_date(value: float | int | datetime) -> str:
    """Format a date strictly as MMM DD, YYYY (e.g., DEC 09, 2026)."""
    dt = _to_datetime(value)
    return dt.strftime("%b %d, %Y").upper()


def format_timestamp(value: float | int | datetime) -> str:
    """Format a timestamp strictly as MMM DD, YYYY, 3:45 PM."""
    dt = _to_datetime(value)
    hour_12 = dt.hour % 12 or 12
    am_pm = "AM" if dt.hour < 12 else "PM"
    return f"{dt.strftime('%b %d, %Y').upper()}, {hour_12}:{dt.minute:02d} {am_pm}"


def format_size(num_bytes: int) -> str:
    """Format byte count into a human-readable string."""
    size = float(max(0, num_bytes))
    units = ("B", "KB", "MB", "GB", "TB")
    for idx, unit in enumerate(units):
        if size < 1024.0 or idx == len(units) - 1:
            if unit in ("B", "KB"):
                return f"{int(round(size))} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return "0 B"


@dataclass
class AppSettings:
    """Persisted user preferences and isolated tool folder states."""

    duplicates_roots: list[str] = field(default_factory=list)
    duplicates_checked: list[str] = field(default_factory=list)
    organizer_roots: list[str] = field(default_factory=list)
    organizer_checked: list[str] = field(default_factory=list)
    organizer_destination: str = ""
    organizer_mode: str = "copy"  # "copy" | "move"
    auto_select_rule: str = "oldest"  # "oldest" | "newest" | "preferred_folder"
    preferred_folder: str = ""
    permanent_delete: bool = False
    show_welcome_card: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        """Create an AppSettings instance from a JSON dictionary safely."""
        valid_rules = {"oldest", "newest", "preferred_folder"}
        valid_modes = {"copy", "move"}

        rule = data.get("auto_select_rule", "oldest")
        if rule not in valid_rules:
            rule = "oldest"

        mode = data.get("organizer_mode", "copy")
        if mode not in valid_modes:
            mode = "copy"

        return cls(
            duplicates_roots=[str(p) for p in data.get("duplicates_roots", []) if isinstance(p, str)],
            duplicates_checked=[str(p) for p in data.get("duplicates_checked", []) if isinstance(p, str)],
            organizer_roots=[str(p) for p in data.get("organizer_roots", []) if isinstance(p, str)],
            organizer_checked=[str(p) for p in data.get("organizer_checked", []) if isinstance(p, str)],
            organizer_destination=str(data.get("organizer_destination", "")),
            organizer_mode=mode,
            auto_select_rule=rule,
            preferred_folder=str(data.get("preferred_folder", "")),
            permanent_delete=bool(data.get("permanent_delete", False)),
            show_welcome_card=bool(data.get("show_welcome_card", True)),
        )


class SettingsManager:
    """Load and save application settings to settings.json."""

    def __init__(self, settings_path: Path | None = None) -> None:
        self.path = Path(settings_path) if settings_path else DEFAULT_SETTINGS_PATH
        self.settings = self.load()

    def load(self) -> AppSettings:
        """Load settings from disk, returning defaults if missing or invalid."""
        if not self.path.exists():
            return AppSettings()
        try:
            raw = self.path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, dict):
                return AppSettings.from_dict(data)
        except (OSError, json.JSONDecodeError):
            pass
        return AppSettings()

    def save(self) -> None:
        """Persist current settings to disk."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(asdict(self.settings), indent=2)
        self.path.write_text(payload, encoding="utf-8")
