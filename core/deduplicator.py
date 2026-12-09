"""Content-based exact duplicate detection and safe deletion for alyxkeep."""

from __future__ import annotations

import hashlib
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

PARTIAL_HASH_THRESHOLD = 10 * 1024 * 1024  # 10 MB
PARTIAL_CHUNK_SIZE = 64 * 1024  # 64 KB
FULL_CHUNK_SIZE = 1024 * 1024  # 1 MB

ProgressCallback = Callable[[float, str], None]


@dataclass
class FileEntry:
    """Represents a single file in a duplicate group."""

    path: Path
    size: int
    modified_ts: float
    keep: bool = False


@dataclass
class DuplicateGroup:
    """Represents a group of byte-for-byte identical files."""

    file_hash: str
    size: int
    entries: list[FileEntry] = field(default_factory=list)

    @property
    def all_marked_delete(self) -> bool:
        """Return True if every copy in this group is marked for deletion."""
        return len(self.entries) > 0 and all(not e.keep for e in self.entries)

    @property
    def recoverable_bytes(self) -> int:
        """Total bytes that will be freed based on current Keep/Delete marks."""
        return sum(e.size for e in self.entries if not e.keep)


def collect_files_from_checked_folders(
    checked_folders: Iterable[Path],
    cancel_event: threading.Event | None = None,
    errors_out: list[tuple[Path, str]] | None = None,
) -> list[FileEntry]:
    """Collect regular files strictly inside the explicitly checked folders."""
    entries: list[FileEntry] = []
    seen_dirs: set[Path] = set()
    seen_files: set[Path] = set()

    for raw_folder in checked_folders:
        if cancel_event and cancel_event.is_set():
            break
        folder = Path(raw_folder)
        try:
            resolved_dir = folder.resolve()
        except OSError as exc:
            if errors_out is not None:
                errors_out.append((folder, str(exc)))
            continue
        if resolved_dir in seen_dirs or not resolved_dir.is_dir():
            continue
        seen_dirs.add(resolved_dir)

        try:
            for item in resolved_dir.iterdir():
                if cancel_event and cancel_event.is_set():
                    break
                try:
                    if item.is_symlink() or not item.is_file():
                        continue
                    resolved_file = item.resolve()
                    if resolved_file in seen_files:
                        continue
                    stat = item.stat()
                    seen_files.add(resolved_file)
                    entries.append(
                        FileEntry(
                            path=item,
                            size=stat.st_size,
                            modified_ts=stat.st_mtime,
                        )
                    )
                except OSError:
                    continue
        except OSError as exc:
            if errors_out is not None:
                errors_out.append((resolved_dir, str(exc)))
            continue

    return entries


def compute_partial_sha256(path: Path, size: int) -> str:
    """Compute a fast SHA-256 over first, middle, and last 64 KB chunks."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        # First chunk
        hasher.update(fh.read(PARTIAL_CHUNK_SIZE))
        # Middle chunk
        if size > PARTIAL_CHUNK_SIZE * 2:
            mid_offset = max(0, (size // 2) - (PARTIAL_CHUNK_SIZE // 2))
            fh.seek(mid_offset)
            hasher.update(fh.read(PARTIAL_CHUNK_SIZE))
        # Last chunk
        if size > PARTIAL_CHUNK_SIZE:
            end_offset = max(0, size - PARTIAL_CHUNK_SIZE)
            fh.seek(end_offset)
            hasher.update(fh.read(PARTIAL_CHUNK_SIZE))
    return hasher.hexdigest()


def compute_full_sha256(
    path: Path,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Compute full SHA-256 hash of a file. Returns None if cancelled."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            if cancel_event and cancel_event.is_set():
                return None
            chunk = fh.read(FULL_CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def find_duplicates(
    checked_folders: Iterable[Path],
    auto_select_rule: str = "oldest",
    preferred_folder: str = "",
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> list[DuplicateGroup]:
    """Run two-stage exact duplicate detection across checked folders."""
    if progress_callback:
        progress_callback(0.05, "Scanning checked folders...")

    folder_errors: list[tuple[Path, str]] = []
    all_files = collect_files_from_checked_folders(
        checked_folders,
        cancel_event=cancel_event,
        errors_out=folder_errors,
    )
    if cancel_event and cancel_event.is_set():
        return []
    if not all_files and folder_errors:
        first_path, first_err = folder_errors[0]
        raise PermissionError(f"Cannot read {first_path}: {first_err}")

    if progress_callback:
        progress_callback(0.15, f"Grouping {len(all_files)} files by size...")

    size_groups: dict[int, list[FileEntry]] = defaultdict(list)
    for entry in all_files:
        size_groups[entry.size].append(entry)

    candidates = [grp for grp in size_groups.values() if len(grp) >= 2]
    if not candidates:
        if progress_callback:
            progress_callback(1.0, "Scan complete. No duplicates found.")
        return []

    # Stage 2A: Partial hash for files > 10 MB
    large_files = [e for grp in candidates if grp[0].size > PARTIAL_HASH_THRESHOLD for e in grp]
    small_groups = [grp for grp in candidates if grp[0].size <= PARTIAL_HASH_THRESHOLD]

    partial_candidates: list[list[FileEntry]] = list(small_groups)
    total_partial = len(large_files)

    if total_partial > 0:
        partial_buckets: dict[tuple[int, str], list[FileEntry]] = defaultdict(list)
        for idx, entry in enumerate(large_files, start=1):
            if cancel_event and cancel_event.is_set():
                return []
            try:
                p_hash = compute_partial_sha256(entry.path, entry.size)
                partial_buckets[(entry.size, p_hash)].append(entry)
            except OSError:
                continue
            if progress_callback and (idx % 5 == 0 or idx == total_partial):
                frac = 0.15 + 0.25 * (idx / total_partial)
                progress_callback(frac, f"Quick-hashing large files ({idx}/{total_partial})...")

        for grp in partial_buckets.values():
            if len(grp) >= 2:
                partial_candidates.append(grp)

    # Stage 2B: Full SHA-256 for all remaining candidates
    files_to_full_hash = [e for grp in partial_candidates for e in grp]
    total_full = len(files_to_full_hash)
    if total_full == 0:
        if progress_callback:
            progress_callback(1.0, "Scan complete. No duplicates found.")
        return []

    full_buckets: dict[tuple[int, str], list[FileEntry]] = defaultdict(list)
    for idx, entry in enumerate(files_to_full_hash, start=1):
        if cancel_event and cancel_event.is_set():
            return []
        try:
            f_hash = compute_full_sha256(entry.path, cancel_event)
            if f_hash is None:
                return []
            full_buckets[(entry.size, f_hash)].append(entry)
        except OSError:
            continue
        if progress_callback and (idx % 3 == 0 or idx == total_full):
            frac = 0.40 + 0.58 * (idx / total_full)
            progress_callback(frac, f"Verifying exact SHA-256 ({idx}/{total_full})...")

    groups = [
        DuplicateGroup(file_hash=f_hash, size=size, entries=entries)
        for (size, f_hash), entries in full_buckets.items()
        if len(entries) >= 2
    ]

    # Sort groups by largest recoverable space first
    groups.sort(key=lambda g: g.size * (len(g.entries) - 1), reverse=True)
    apply_auto_select(groups, rule=auto_select_rule, preferred_folder=preferred_folder)

    if progress_callback:
        progress_callback(1.0, f"Scan complete. Found {len(groups)} duplicate group(s).")

    return groups


def apply_auto_select(
    groups: list[DuplicateGroup],
    rule: str = "oldest",
    preferred_folder: str = "",
) -> None:
    """Mark 1 copy as Keep and remaining copies as Delete in each group."""
    pref_path: Path | None = None
    if rule == "preferred_folder" and preferred_folder.strip():
        try:
            pref_path = Path(preferred_folder.strip()).resolve()
        except OSError:
            pref_path = None

    for group in groups:
        if not group.entries:
            continue

        def sort_key(entry: FileEntry) -> tuple:
            path_str = str(entry.path)
            if rule == "newest":
                return (-entry.modified_ts, len(path_str), path_str)
            if rule == "shortest_path":
                return (len(path_str), entry.modified_ts, path_str)
            if rule == "preferred_folder" and pref_path is not None:
                try:
                    in_pref = 0 if entry.path.resolve().is_relative_to(pref_path) else 1
                except OSError:
                    in_pref = 1
                return (in_pref, entry.modified_ts, len(path_str), path_str)
            # Default: oldest date first, shortest path tie-breaker
            return (entry.modified_ts, len(path_str), path_str)

        sorted_entries = sorted(group.entries, key=sort_key)
        keep_target = sorted_entries[0]
        for entry in group.entries:
            entry.keep = entry is keep_target


def delete_files(
    paths: Iterable[Path],
    permanent: bool = False,
) -> tuple[list[Path], list[tuple[Path, str]]]:
    """Delete files via Recycle Bin / Trash (send2trash) or permanently."""
    deleted: list[Path] = []
    errors: list[tuple[Path, str]] = []

    if not permanent:
        from send2trash import send2trash  # Imported lazily for clean testability

    for raw_path in paths:
        target = Path(raw_path)
        try:
            if not target.exists():
                errors.append((target, "File no longer exists."))
                continue
            if permanent:
                target.unlink()
            else:
                send2trash(str(target))
            deleted.append(target)
        except Exception as exc:  # noqa: BLE001
            errors.append((target, str(exc)))

    return deleted, errors


def delete_entries(
    entries: Iterable[FileEntry],
    permanent: bool = False,
) -> tuple[list[Path], list[tuple[Path, str]]]:
    """Delete scanned FileEntry items, skipping any file modified since the scan."""
    valid_paths: list[Path] = []
    skipped_errors: list[tuple[Path, str]] = []

    for entry in entries:
        try:
            stat = entry.path.stat()
            if stat.st_size != entry.size or abs(stat.st_mtime - entry.modified_ts) > 1e-3:
                skipped_errors.append((entry.path, "Skipped: file changed since scan."))
                continue
            valid_paths.append(entry.path)
        except OSError as exc:
            skipped_errors.append((entry.path, str(exc)))

    deleted, del_errors = delete_files(valid_paths, permanent=permanent)
    return deleted, skipped_errors + del_errors
