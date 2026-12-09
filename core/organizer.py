"""Media & File Organizer engine with collision safety and undo support for alyxkeep."""

from __future__ import annotations

import json
import shutil
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable

from core.deduplicator import collect_files_from_checked_folders
from core.settings import DEFAULT_UNDO_LOG_PATH

ProgressCallback = Callable[[float, str], None]

CATEGORY_EXTENSIONS: dict[str, set[str]] = {
    "Photos": {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif",
        ".heic", ".heif", ".raw", ".cr2", ".nef", ".arw", ".dng", ".svg", ".ico",
    },
    "Videos": {
        ".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm", ".m4v",
        ".mpg", ".mpeg", ".3gp", ".mts", ".m2ts",
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt",
        ".rtf", ".csv", ".md", ".odt", ".ods", ".odp", ".epub", ".pages",
        ".numbers", ".key", ".json", ".xml", ".yaml", ".yml",
    },
    "Audio": {
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a", ".opus",
        ".aiff", ".alac",
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".cab",
    },
}


@dataclass
class OrganizePlanItem:
    """Represents a single planned file copy or move operation."""

    source: Path
    category: str
    target: Path


def categorize_file(path: Path) -> str:
    """Return one of Photos, Videos, Documents, Audio, Archives, or Others."""
    ext = path.suffix.lower()
    for category, extensions in CATEGORY_EXTENSIONS.items():
        if ext in extensions:
            return category
    return "Others"


def resolve_unique_target(target_path: Path, reserved: set[Path] | None = None) -> Path:
    """Return a non-colliding target path by appending _1, _2, etc. if needed."""
    reserved_set = reserved if reserved is not None else set()
    candidate = target_path
    counter = 1
    while candidate.exists() or candidate in reserved_set:
        candidate = target_path.with_name(f"{target_path.stem}_{counter}{target_path.suffix}")
        counter += 1
    reserved_set.add(candidate)
    return candidate


def validate_destination(
    checked_folders: Iterable[Path],
    destination_dir: Path,
) -> str | None:
    """Return an error message if destination is inside any checked source folder."""
    try:
        resolved_dest = Path(destination_dir).resolve()
    except OSError as exc:
        return f"Invalid destination folder: {exc}"

    for raw_folder in checked_folders:
        try:
            resolved_src = Path(raw_folder).resolve()
        except OSError:
            continue
        if resolved_dest == resolved_src or resolved_dest.is_relative_to(resolved_src):
            return "Destination folder cannot be inside a selected source folder."
    return None


def build_organize_preview(
    checked_folders: Iterable[Path],
    destination_dir: Path,
) -> list[OrganizePlanItem]:
    """Build a collision-safe preview of files to organize from checked folders."""
    checked_list = list(checked_folders)
    err = validate_destination(checked_list, destination_dir)
    if err:
        raise ValueError(err)

    dest = Path(destination_dir)
    entries = collect_files_from_checked_folders(checked_list)
    plan: list[OrganizePlanItem] = []
    reserved_targets: set[Path] = set()

    for entry in sorted(entries, key=lambda e: str(e.path).lower()):
        category = categorize_file(entry.path)
        category_dir = dest / category
        raw_target = category_dir / entry.path.name

        try:
            if entry.path.resolve() == raw_target.resolve():
                continue
        except OSError:
            pass

        unique_target = resolve_unique_target(raw_target, reserved_targets)
        plan.append(OrganizePlanItem(source=entry.path, category=category, target=unique_target))

    return plan


def execute_organize(
    plan: list[OrganizePlanItem],
    mode: str = "copy",
    undo_log_path: Path | None = None,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> tuple[int, list[tuple[Path, str]]]:
    """Execute a previewed organize plan in copy or move mode."""
    is_move = mode == "move"
    log_path = Path(undo_log_path) if undo_log_path else DEFAULT_UNDO_LOG_PATH
    moved_records: list[dict[str, str]] = []
    errors: list[tuple[Path, str]] = []
    completed = 0
    total = len(plan)

    if total == 0:
        if progress_callback:
            progress_callback(1.0, "Nothing to organize.")
        return 0, []

    for idx, item in enumerate(plan, start=1):
        if cancel_event and cancel_event.is_set():
            break
        try:
            if not item.source.exists():
                errors.append((item.source, "Source file no longer exists."))
                continue

            item.target.parent.mkdir(parents=True, exist_ok=True)
            final_target = resolve_unique_target(item.target)

            if is_move:
                shutil.move(str(item.source), str(final_target))
                moved_records.append(
                    {
                        "source": str(item.source),
                        "target": str(final_target),
                    }
                )
            else:
                shutil.copy2(str(item.source), str(final_target))
            completed += 1
        except Exception as exc:  # noqa: BLE001
            errors.append((item.source, str(exc)))

        if progress_callback and (idx % 5 == 0 or idx == total):
            verb = "Moving" if is_move else "Copying"
            progress_callback(idx / total, f"{verb} files ({idx}/{total})...")

    if is_move and moved_records:
        payload = {
            "timestamp": datetime.now().isoformat(),
            "operations": moved_records,
        }
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return completed, errors


def has_undo_log(undo_log_path: Path | None = None) -> bool:
    """Return True if a non-empty undo_log.json exists."""
    log_path = Path(undo_log_path) if undo_log_path else DEFAULT_UNDO_LOG_PATH
    if not log_path.exists():
        return False
    try:
        data = json.loads(log_path.read_text(encoding="utf-8"))
        ops = data.get("operations", [])
        return isinstance(ops, list) and len(ops) > 0
    except (OSError, json.JSONDecodeError):
        return False


def undo_last_organize(
    undo_log_path: Path | None = None,
) -> tuple[int, list[tuple[Path, str]]]:
    """Restore moved files recorded in undo_log.json back to original locations."""
    log_path = Path(undo_log_path) if undo_log_path else DEFAULT_UNDO_LOG_PATH
    if not log_path.exists():
        return 0, []

    try:
        data = json.loads(log_path.read_text(encoding="utf-8"))
        operations = data.get("operations", [])
    except (OSError, json.JSONDecodeError) as exc:
        return 0, [(log_path, str(exc))]

    restored = 0
    errors: list[tuple[Path, str]] = []

    for op in reversed(operations):
        src = Path(op.get("source", ""))
        tgt = Path(op.get("target", ""))
        if not tgt.exists():
            errors.append((tgt, "Moved file not found at target location."))
            continue
        try:
            src.parent.mkdir(parents=True, exist_ok=True)
            restore_dest = resolve_unique_target(src) if src.exists() else src
            shutil.move(str(tgt), str(restore_dest))
            restored += 1
        except Exception as exc:  # noqa: BLE001
            errors.append((tgt, str(exc)))

    try:
        log_path.unlink(missing_ok=True)
    except OSError:
        pass

    return restored, errors
